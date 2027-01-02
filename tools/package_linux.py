#!/usr/bin/env python3
"""Build the Linux release: an AppImage of the setup program and what it needs to build the game.

The release holds no game files and no code translated from them. Files are taken by name or
from the SDK and tool installs, never from a game build, so nothing else gets in. Runs on
Ubuntu 24.04, whose glibc is the oldest the release then supports.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.fetch_release_tools import LINUX_LLVM_PROGRAMS
from tools.package_release import (
    OUTPUT_DIR, SDK_SOURCE, SOURCE_FILES, BUILD_KEY_FILES, PackageError, _tree, build_key,
    is_release_sdk_file,
)

KIT = "build-kit"
GLIBC = "2.39"  # Ubuntu 24.04, the system the release is built on.
GCC = "13"
TRIPLET = "x86_64-linux-gnu"
BUILT_PROGRAM = "raccoon_recompiled"

# The Windows sources, with the Linux toolchain in place of the Windows one.
LINUX_SOURCE_FILES = tuple(
    pair for pair in SOURCE_FILES if pair[1] != "toolchain.cmake"
) + (
    ("packaging/player/toolchain-linux.cmake", "toolchain-linux.cmake"),
    ("packaging/player/fetch_sysroot.cmake", "fetch_sysroot.cmake"),
)
LINUX_BUILD_KEY_FILES = tuple(
    name for name in BUILD_KEY_FILES if name != "src/launcher/setup_main.cpp"
) + ("src/launcher/setup_main_linux.cpp", "packaging/linux/sysroot.txt", "tools/package_linux.py")

# GCC's start files and static and link-time libraries, from usr/lib/gcc/<triplet>/<version>.
GCC_FILES = (
    "crtbegin.o", "crtbeginS.o", "crtbeginT.o", "crtend.o", "crtendS.o", "libgcc.a", "libgcc_eh.a",
    "libgcc_s.so", "libstdc++.so", "libstdc++exp.a", "libstdc++fs.a", "libsupc++.a", "libatomic.so",
)
# The C++ libraries the built game loads, carried for PCs whose own are older.
RUNTIME_LIBRARIES = ("libstdc++.so.6", "libgcc_s.so.1", "libatomic.so.1")
# Part of every Linux system, or (the C++ libraries) carried in build-kit/runtime.
SYSTEM_LIBRARIES = (
    "linux-vdso", "ld-linux", "libc.so", "libm.so", "libdl.so", "libpthread.so", "librt.so",
    "libresolv.so", "libstdc++.so", "libgcc_s.so", "libatomic.so",
)


def appimage_name(version: str) -> str:
    return f"RaccoonRecompiled-v{version}-Linux-x64.AppImage"


def linux_manifest(manifest: dict, version: str) -> dict:
    """The Windows zip's RecompLauncher manifest, changed to fit the AppImage that holds it."""
    result = json.loads(json.dumps(manifest))
    program = [appimage_name(version)]
    result["start"]["program"] = program
    prepare = result["prepare"]
    prepare["program"] = program
    prepare["done"] = ["{install}/built/" + BUILT_PROGRAM]
    options = [option for option in prepare.get("options", [])
               if "linux" in option.get("os", ["linux"])]
    if options:
        prepare["options"] = options
    else:
        prepare.pop("options", None)
    # Vulkan is the only graphics backend on Linux.
    # Online play is Windows only for now, and the graphics backend has one choice here.
    hidden = {"graphics_backend", "online_play"}
    result["settings"] = [s for s in result["settings"] if s["id"] not in hidden]
    result["actions"] = [a for a in result["actions"] if a["id"] != "netplay"]
    result["system"] = {"linux": {"glibc": GLIBC}}
    return result


def needed_libraries(ldd_output: str) -> list[Path]:
    """The library files "ldd" resolved that a release has to carry. Raises on a missing one."""
    found = []
    for line in ldd_output.splitlines():
        name, arrow, target = line.strip().partition(" => ")
        if not arrow or name.startswith(SYSTEM_LIBRARIES):
            continue
        if target.startswith("not found"):
            raise PackageError(f"a build tool needs {name}, which this machine does not have")
        found.append(Path(target.rsplit(" (", 1)[0]))
    return found


def link_chain(path: Path) -> list[Path]:
    """A file, preceded by the links that lead to it."""
    chain = [path]
    while chain[-1].is_symlink():
        chain.append(chain[-1].parent / os.readlink(chain[-1]))
    return chain


def collect_files(
    *, version_file: Path, launcher: Path, sdk: Path, llvm: Path, cmake: Path, ninja: Path,
    gcc_root: Path, tool_licenses: Path, project_root: Path = PROJECT_ROOT,
) -> list[tuple[Path, str]]:
    """Returns (source, name in the AppImage) pairs, or raises if any source is missing."""
    packaging = project_root / "packaging" / "linux"
    files = [
        (launcher, "AppRun"),
        (version_file, f"{KIT}/version.txt"),
        (packaging / "sysroot.txt", f"{KIT}/sysroot.txt"),
        (packaging / "raccoon-recompiled.desktop", "raccoon-recompiled.desktop"),
        (packaging / "raccoon-recompiled.svg", "raccoon-recompiled.svg"),
    ]
    files += [(project_root / name, name)
              for name in ("README.md", "CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.md")]
    files += [(project_root / source, f"{KIT}/source/{name}")
              for source, name in LINUX_SOURCE_FILES]
    excrypt = project_root / "third_party" / "rexglue-sdk" / "thirdparty" / "excrypt"
    files += _tree(excrypt / "src", f"{KIT}/source/excrypt/src",
                   lambda path: path.suffix in (".c", ".cpp", ".h", ".hpp", ".inl"))
    files += _tree(sdk, f"{KIT}/sdk", is_release_sdk_file)

    programs: dict[Path, None] = {}
    for name in LINUX_LLVM_PROGRAMS:
        programs.update(dict.fromkeys(link_chain(llvm / "bin" / name)))
    files += [(path, f"{KIT}/tools/llvm/bin/{path.name}") for path in programs]
    files += _tree(llvm / "lib" / "clang", f"{KIT}/tools/llvm/lib/clang",
                   lambda path: "include" in path.parts
                   or path.name.startswith(("libclang_rt.builtins", "clang_rt.crt")))
    files.append((cmake / "bin" / "cmake", f"{KIT}/tools/cmake/bin/cmake"))
    files += _tree(cmake / "share", f"{KIT}/tools/cmake/share",
                   lambda path: not {"Help", "Licenses"} & set(path.parts))
    files.append((ninja, f"{KIT}/tools/ninja/ninja"))

    usr = gcc_root / "usr"
    for folder in (f"include/c++/{GCC}", f"include/{TRIPLET}/c++/{GCC}"):
        files += _tree(usr / folder, f"{KIT}/gcc/usr/{folder}")
    library = f"lib/gcc/{TRIPLET}/{GCC}"
    files += [(usr / library / name, f"{KIT}/gcc/usr/{library}/{name}") for name in GCC_FILES]
    for name in RUNTIME_LIBRARIES:
        source = usr / "lib" / TRIPLET / name
        files.append((source, f"{KIT}/gcc/usr/lib/{TRIPLET}/{name}"))
        files.append((source, f"{KIT}/runtime/{name}"))

    files += _tree(tool_licenses, "licenses/tools")
    files += _tree(sdk / "licenses", "licenses")
    missing = [name for source, name in files if not source.is_file()]
    if missing:
        raise PackageError("missing files: " + ", ".join(missing))
    return files


def stage(files: list[tuple[Path, str]], app_dir: Path) -> None:
    """Copies the files into the AppDir. Links stay links, except GCC's, which lead elsewhere."""
    shutil.rmtree(app_dir, ignore_errors=True)
    for source, name in files:
        target = app_dir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        keep_link = not name.startswith((f"{KIT}/gcc/", f"{KIT}/runtime/"))
        shutil.copy2(source, target, follow_symlinks=not keep_link)


def add_tool_libraries(app_dir: Path) -> list[Path]:
    """Copies the libraries the build tools need beyond a basic system, and returns their files."""
    kit = app_dir / KIT
    tools = [kit / "tools" / "llvm" / "bin" / "clang", kit / "tools" / "llvm" / "bin" / "lld",
             kit / "tools" / "llvm" / "bin" / "llvm-ar", kit / "tools" / "cmake" / "bin" / "cmake",
             kit / "tools" / "ninja" / "ninja", kit / "sdk" / "bin" / "rexglue"]
    environment = dict(os.environ, LD_LIBRARY_PATH=str(kit / "sdk" / "lib"))
    libraries: dict[Path, None] = {}
    for tool in tools:
        output = subprocess.run(["ldd", str(tool)], env=environment, check=True,
                                capture_output=True, text=True).stdout
        for library in needed_libraries(output):
            if not library.resolve().is_relative_to(app_dir.resolve()):
                libraries[library] = None
    (kit / "tools" / "lib").mkdir(parents=True, exist_ok=True)
    for library in libraries:
        shutil.copy2(library, kit / "tools" / "lib" / library.name)
    return list(libraries)


def add_library_licenses(libraries: list[Path], app_dir: Path) -> None:
    """Adds the Ubuntu license file of each package a carried library came from."""
    folder = app_dir / "licenses" / "tools"
    for library in [*libraries, Path(f"/usr/lib/{TRIPLET}/libstdc++.so.6")]:
        # dpkg knows a file by the path its package installed, which may be under /lib.
        paths = [str(library), str(library.resolve()),
                 str(library.resolve()).removeprefix("/usr")]
        for path in paths:
            found = subprocess.run(["dpkg", "-S", path], check=False, capture_output=True, text=True)
            if found.returncode == 0:
                break
        else:
            raise PackageError(f"no package is known for {library}, so its license is missing")
        package = found.stdout.split(":", 1)[0]
        shutil.copyfile(Path("/usr/share/doc") / package / "copyright", folder / f"{package}.txt")


def write_appimage(app_dir: Path, archive: Path, appimagetool: Path, runtime: Path) -> str:
    """Writes the AppImage and a .sha256 file beside it, and returns the checksum."""
    # appimagetool is an AppImage itself; a build container has no FUSE to mount it with.
    environment = dict(os.environ, ARCH="x86_64", APPIMAGE_EXTRACT_AND_RUN="1")
    subprocess.run(
        [str(appimagetool), "--no-appstream", "--runtime-file", str(runtime), str(app_dir),
         str(archive)],
        env=environment, check=True,
    )
    with archive.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    checksum = archive.with_name(archive.name + ".sha256")
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="utf-8", newline="\n")
    return digest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="release version, such as 0.1.0")
    parser.add_argument("--launcher", type=Path, required=True, help="the built orc_launcher")
    parser.add_argument("--sdk", type=Path, required=True, help="installed SDK folder")
    parser.add_argument("--llvm", type=Path, required=True, help="LLVM folder holding bin and lib")
    parser.add_argument("--cmake", type=Path, required=True, help="CMake folder holding bin and share")
    parser.add_argument("--ninja", type=Path, required=True, help="the ninja program")
    parser.add_argument("--appimagetool", type=Path, required=True)
    parser.add_argument("--appimage-runtime", type=Path, required=True)
    parser.add_argument("--tool-licenses", type=Path, required=True,
                        help="folder with the license texts of the tools")
    parser.add_argument("--gcc-root", type=Path, default=Path("/"),
                        help="system to take GCC's C++ library from")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        print("The version must look like 0.1.0.", file=sys.stderr)
        return 2
    archive = OUTPUT_DIR / appimage_name(args.version)
    app_dir = OUTPUT_DIR / "AppDir"
    try:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        version_file = OUTPUT_DIR / "version-linux.txt"
        sdk_commit = subprocess.run(
            ["git", "-C", str(SDK_SOURCE), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        version_file.write_text(
            build_key(PROJECT_ROOT, sdk_commit, LINUX_SOURCE_FILES, LINUX_BUILD_KEY_FILES),
            encoding="utf-8")
        files = collect_files(
            version_file=version_file, launcher=args.launcher, sdk=args.sdk, llvm=args.llvm,
            cmake=args.cmake, ninja=args.ninja, gcc_root=args.gcc_root,
            tool_licenses=args.tool_licenses,
        )
        stage(files, app_dir)
        (app_dir / "AppRun").chmod(0o755)
        shutil.copyfile(app_dir / "raccoon-recompiled.svg", app_dir / ".DirIcon")
        manifest = json.loads(
            (PROJECT_ROOT / "packaging" / "recomplauncher" / "recomplauncher.json")
            .read_text(encoding="utf-8"))
        (app_dir / "recomplauncher.json").write_text(
            json.dumps(linux_manifest(manifest, args.version), indent=2) + "\n", encoding="utf-8")
        add_library_licenses(add_tool_libraries(app_dir), app_dir)
        digest = write_appimage(app_dir, archive, args.appimagetool.resolve(),
                                args.appimage_runtime.resolve())
    except (PackageError, OSError, subprocess.CalledProcessError) as error:
        print(f"Packaging failed: {error}", file=sys.stderr)
        return 1
    print(f"{archive.name}: sha256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
