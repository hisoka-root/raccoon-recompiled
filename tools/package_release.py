#!/usr/bin/env python3
"""Zip the Windows release: the setup program and what it needs to build the game.

The release holds no game files and no code translated from them. Files are taken by name or
from the SDK and tool installs, never from a game build, so nothing else gets in.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "out" / "release"
SDK_SOURCE = PROJECT_ROOT / "third_party" / "rexglue-sdk"
FFMPEG_DIR = SDK_SOURCE / "thirdparty" / "FFmpeg"
# The commit THIRD_PARTY_NOTICES.md names. The LGPL requires offering exactly the source used.
FFMPEG_COMMIT = "0604b464c7cb4ebc94940cf1f324a3b26b87717c"

PROGRAM = "raccoon_recompiled.exe"
KIT = "build-kit"
# Microsoft Visual C++ runtime files the built game imports, shipped beside it.
RUNTIME_FILES = (
    "msvcp140.dll",
    "msvcp140_atomic_wait.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
)
LLVM_PROGRAMS = (
    "clang.exe", "clang++.exe", "lld-link.exe", "llvm-ar.exe", "llvm-ranlib.exe", "llvm-rc.exe",
)
# The project's own files the player-side build compiles, as (source, name under source/).
SOURCE_FILES = (
    ("packaging/player/CMakeLists.txt", "CMakeLists.txt"),
    ("packaging/player/toolchain.cmake", "toolchain.cmake"),
    ("cmake/orc_title.cmake", "orc_title.cmake"),
    ("known_builds.toml", "known_builds.toml"),
    ("config/raccoon_manifest.toml.in", "config/raccoon_manifest.toml.in"),
    ("config/addresses_base.toml", "config/addresses_base.toml"),
    ("config/addresses_tu3.toml", "config/addresses_tu3.toml"),
    ("src/runtime/recompiled_main.cpp", "src/runtime/recompiled_main.cpp"),
    ("src/runtime/recompiled_hooks.cpp", "src/runtime/recompiled_hooks.cpp"),
    ("src/launcher/game_folder.cpp", "src/launcher/game_folder.cpp"),
    ("src/launcher/game_folder.h", "src/launcher/game_folder.h"),
)
# What decides the contents of the game built on the player's PC, besides SOURCE_FILES, the SDK
# commit and the SDK patches. The setup program's own sources are here for the library versions and
# build options they hold.
BUILD_KEY_FILES = (
    "src/launcher/setup_main.cpp",
    "src/launcher/setup_plan.cpp",
    "src/launcher/setup_plan.h",
    "tools/setup_sdk.py",
    "tools/apply_sdk_patches.py",
    "tools/fetch_release_tools.py",
)


class PackageError(Exception):
    pass


def build_key(project_root: Path, sdk_commit: str, sources=SOURCE_FILES,
              extra=BUILD_KEY_FILES) -> str:
    """Setup rebuilds the game only when this differs from the key it last built with.

    It hashes the inputs, not the SDK's binaries, which differ on every release build.
    """
    names = [source for source, _ in sources] + list(extra)
    names += sorted(f"patches/{path.name}" for path in (project_root / "patches").glob("*.patch"))
    digest = hashlib.sha256(sdk_commit.encode())
    for name in names:
        content = (project_root / name).read_bytes().replace(b"\r\n", b"\n")
        digest.update(f"\0{name}\0{len(content)}\0".encode() + content)
    return f"build-{digest.hexdigest()[:16]}"


def _tree(folder: Path, prefix: str, keep=lambda path: True) -> list[tuple[Path, str]]:
    files = [
        (path, f"{prefix}/{path.relative_to(folder).as_posix()}")
        for path in sorted(folder.rglob("*"))
        if path.is_file() and keep(path)
    ]
    if not files:
        raise PackageError(f"nothing to package from {folder}")
    return files

# Zip files hold no time zone. A file stamped on a UTC build machine can look hours in the future on a
# player's PC, and the build on that PC then never settles. A fixed date in the past avoids that.
ARCHIVE_TIME = (2000, 1, 1, 0, 0, 0)


def is_release_sdk_file(path: Path) -> bool:
    """Leaves out symbols, logs and the SDK's debug and relwithdebinfo builds."""
    if path.suffix == ".pdb" or "logs" in path.parts:
        return False
    # The package config files of those builds, which check that their libraries exist.
    if path.suffix == ".cmake" and path.stem.lower().endswith(("-debug", "-relwithdebinfo")):
        return False
    if path.suffix in (".dll", ".lib", ".exe"):
        # A debug build is named after its release build plus "d" or "rd".
        for ending in ("rd", "d"):
            if path.stem.endswith(ending):
                if path.with_name(path.stem[: -len(ending)] + path.suffix).is_file():
                    return False
    return True


def collect_files(
    *, version_file: Path, launcher: Path, sdk: Path, llvm: Path, cmake: Path, ninja: Path,
    xwin: Path, runtime_dir: Path, tool_licenses: Path, project_root: Path = PROJECT_ROOT,
) -> list[tuple[Path, str]]:
    """Returns (source, name in the archive) pairs, or raises if any source is missing."""
    files = [
        (launcher, PROGRAM),
        (version_file, f"{KIT}/version.txt"),
        (project_root / "packaging" / "recomplauncher" / "recomplauncher.json",
         "recomplauncher.json"),
    ]
    files += [(project_root / name, name)
              for name in ("README.md", "CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.md")]
    files += [(project_root / source, f"{KIT}/source/{name}") for source, name in SOURCE_FILES]
    excrypt = project_root / "third_party" / "rexglue-sdk" / "thirdparty" / "excrypt"
    files += _tree(excrypt / "src", f"{KIT}/source/excrypt/src",
                   lambda path: path.suffix in (".c", ".cpp", ".h", ".hpp", ".inl"))
    files += _tree(sdk, f"{KIT}/sdk", is_release_sdk_file)
    files += [(llvm / "bin" / name, f"{KIT}/tools/llvm/bin/{name}") for name in LLVM_PROGRAMS]
    # Clang's own headers and runtime library. Other DLLs the tools need sit beside them.
    files += [(path, f"{KIT}/tools/llvm/bin/{path.name}")
              for path in sorted((llvm / "bin").glob("*.dll"))
              if path.name.lower().startswith(("msvcp", "vcruntime", "zlib", "libzstd", "libxml"))]
    files += _tree(llvm / "lib" / "clang", f"{KIT}/tools/llvm/lib/clang",
                   lambda path: "include" in path.parts
                   or path.name.startswith("clang_rt.builtins-x86_64"))
    files.append((cmake / "bin" / "cmake.exe", f"{KIT}/tools/cmake/bin/cmake.exe"))
    files += _tree(cmake / "share", f"{KIT}/tools/cmake/share",
                   lambda path: not {"Help", "Licenses"} & set(path.parts))
    files.append((ninja, f"{KIT}/tools/ninja/ninja.exe"))
    files.append((xwin, f"{KIT}/tools/xwin/xwin.exe"))
    # For the built game, and beside the SDK's own tools for a PC without them installed.
    files += [(runtime_dir / name, f"{folder}/{name}")
              for folder in (f"{KIT}/runtime", f"{KIT}/sdk/bin") for name in RUNTIME_FILES]
    files += _tree(tool_licenses, "licenses/tools")
    files += _tree(sdk / "licenses", "licenses")
    missing = [name for source, name in files if not source.is_file()]
    if missing:
        raise PackageError("missing files: " + ", ".join(missing))
    return files


def write_archive(files: list[tuple[Path, str]], archive: Path) -> str:
    """Writes the zip and a .sha256 file beside it, and returns the checksum."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
        for source, name in files:
            info = zipfile.ZipInfo.from_file(source, name)
            info.date_time = ARCHIVE_TIME
            info.compress_type = zipfile.ZIP_DEFLATED
            with source.open("rb") as reading, output.open(info, "w") as writing:
                shutil.copyfileobj(reading, writing)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum = archive.with_name(archive.name + ".sha256")
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="utf-8", newline="\n")
    return digest


def write_ffmpeg_source(archive: Path) -> None:
    """Archives the FFmpeg source that was built, to be uploaded beside the program."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(FFMPEG_DIR), *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    try:
        if git("rev-parse", "HEAD") != FFMPEG_COMMIT or git("status", "--porcelain"):
            raise PackageError("FFmpeg differs from the commit in THIRD_PARTY_NOTICES.md")
        git("archive", "--format=zip", f"--output={archive}", FFMPEG_COMMIT)
    except subprocess.CalledProcessError as error:
        raise PackageError("could not archive the FFmpeg source") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="release version, such as 0.1.0")
    parser.add_argument("--launcher", type=Path, required=True, help="the built orc_launcher.exe")
    parser.add_argument("--sdk", type=Path, required=True, help="installed SDK folder")
    parser.add_argument("--llvm", type=Path, required=True, help="LLVM folder holding bin and lib")
    parser.add_argument("--cmake", type=Path, required=True, help="CMake folder holding bin and share")
    parser.add_argument("--ninja", type=Path, required=True, help="ninja.exe")
    parser.add_argument("--xwin", type=Path, required=True, help="xwin.exe")
    parser.add_argument("--runtime-dir", type=Path, required=True,
                        help="folder with the Visual C++ runtime DLLs")
    parser.add_argument("--tool-licenses", type=Path, required=True,
                        help="folder with the license texts of the tools")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        print("The version must look like 0.1.0.", file=sys.stderr)
        return 2
    archive = OUTPUT_DIR / f"RaccoonRecompiled-v{args.version}-Windows-x64.zip"
    try:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        version_file = OUTPUT_DIR / "version.txt"
        sdk_commit = subprocess.run(
            ["git", "-C", str(SDK_SOURCE), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        version_file.write_text(build_key(PROJECT_ROOT, sdk_commit), encoding="utf-8")
        files = collect_files(
            version_file=version_file, launcher=args.launcher, sdk=args.sdk, llvm=args.llvm,
            cmake=args.cmake, ninja=args.ninja, xwin=args.xwin, runtime_dir=args.runtime_dir,
            tool_licenses=args.tool_licenses,
        )
        digest = write_archive(files, archive)
        source = OUTPUT_DIR / f"ffmpeg-source-{FFMPEG_COMMIT[:8]}.zip"
        write_ffmpeg_source(source)
    except (PackageError, OSError, subprocess.CalledProcessError) as error:
        print(f"Packaging failed: {error}", file=sys.stderr)
        return 1
    print(f"{archive.name}: {len(files)} files, sha256 {digest}")
    print(f"{source.name}: upload this with the release")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
