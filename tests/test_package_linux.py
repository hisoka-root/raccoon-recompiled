from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.package_linux import (
    BUILT_PROGRAM, GCC, GCC_FILES, LINUX_BUILD_KEY_FILES, LINUX_LLVM_PROGRAMS,
    LINUX_SOURCE_FILES, RUNTIME_LIBRARIES, TRIPLET, PackageError, collect_files, linux_manifest,
    needed_libraries, stage,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _touch(*paths: Path) -> None:
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")


def _inputs(work: Path) -> dict[str, Path]:
    project, sdk, llvm, cmake, gcc = (
        work / "project", work / "sdk", work / "llvm", work / "cmake", work / "gcc-root")
    _touch(*(project / source for source, _ in LINUX_SOURCE_FILES))
    _touch(*(project / name for name in (
        "README.md", "CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.md",
        "packaging/linux/sysroot.txt", "packaging/linux/raccoon-recompiled.desktop",
        "packaging/linux/raccoon-recompiled.svg",
        "third_party/rexglue-sdk/thirdparty/excrypt/src/excrypt.h")))
    _touch(sdk / "bin" / "rexglue", sdk / "licenses" / "LICENSE")
    _touch(*(llvm / "bin" / name for name in LINUX_LLVM_PROGRAMS))
    _touch(llvm / "lib" / "clang" / "22" / "include" / "stddef.h")
    _touch(cmake / "bin" / "cmake", cmake / "share" / "cmake" / "Modules" / "a.cmake")
    usr = gcc / "usr"
    _touch(usr / "include" / "c++" / GCC / "vector",
           usr / "include" / TRIPLET / "c++" / GCC / "bits" / "c++config.h")
    _touch(*(usr / "lib" / "gcc" / TRIPLET / GCC / name for name in GCC_FILES))
    _touch(*(usr / "lib" / TRIPLET / name for name in RUNTIME_LIBRARIES))
    _touch(work / "tool-licenses" / "LLVM.txt", work / "launcher", work / "version.txt",
           work / "ninja")
    return {
        "version_file": work / "version.txt", "launcher": work / "launcher", "sdk": sdk,
        "llvm": llvm, "cmake": cmake, "ninja": work / "ninja", "gcc_root": gcc,
        "tool_licenses": work / "tool-licenses", "project_root": project,
    }


class PackageLinuxTests(unittest.TestCase):
    def test_app_holds_no_game_or_translated_code(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            work = Path(temporary_directory)
            inputs = _inputs(work)
            _touch(inputs["project_root"] / "generated" / "default" / "recomp.0.cpp",
                   inputs["project_root"] / "default.xex")

            stage(collect_files(**inputs), work / "AppDir")
            names = {path.relative_to(work / "AppDir").as_posix()
                     for path in (work / "AppDir").rglob("*") if path.is_file()}

        self.assertIn("AppRun", names)
        self.assertIn("build-kit/source/toolchain-linux.cmake", names)
        self.assertNotIn("build-kit/source/toolchain.cmake", names)
        self.assertIn("build-kit/runtime/libstdc++.so.6", names)
        self.assertFalse([name for name in names if name.endswith((".xex", "recomp.0.cpp"))])

    def test_reports_missing_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            inputs = _inputs(Path(temporary_directory))
            inputs["ninja"].unlink()
            with self.assertRaisesRegex(PackageError, "ninja"):
                collect_files(**inputs)

    def test_build_key_covers_the_linux_files(self) -> None:
        for name in LINUX_BUILD_KEY_FILES + tuple(source for source, _ in LINUX_SOURCE_FILES):
            self.assertTrue((PROJECT_ROOT / name).is_file(), name)

    def test_manifest_fits_the_appimage(self) -> None:
        shared = json.loads(
            (PROJECT_ROOT / "packaging" / "recomplauncher" / "recomplauncher.json")
            .read_text(encoding="utf-8"))

        manifest = linux_manifest(shared, "1.2.3")

        program = ["RaccoonRecompiled-v1.2.3-Linux-x64.AppImage"]
        self.assertEqual(manifest["start"]["program"], program)
        # The optional DLC pickers must survive on Linux, each with its own file.
        picked = [entry["id"] for entry in manifest["inputs"] if entry.get("role") == "dlc"]
        self.assertEqual(sorted(manifest["start"]["env"].values()),
                         sorted(f"{{input:{name}}}" for name in picked))
        self.assertEqual(manifest["prepare"]["program"], program)
        self.assertEqual(manifest["prepare"]["done"], ["{install}/built/" + BUILT_PROGRAM])
        self.assertNotIn("options", manifest["prepare"])
        self.assertNotIn("graphics_backend", [s["id"] for s in manifest["settings"]])
        self.assertNotIn("online_play", [s["id"] for s in manifest["settings"]])
        self.assertNotIn("netplay", [a["id"] for a in manifest["actions"]])
        self.assertIn("linux", manifest["system"])
        self.assertIn("options", shared["prepare"], "the Windows manifest must stay as it was")

    def test_reads_the_libraries_a_tool_needs(self) -> None:
        output = """\
\tlinux-vdso.so.1 (0x00007ffd)
\tlibz.so.1 => /lib/x86_64-linux-gnu/libz.so.1 (0x00007f1)
\tlibstdc++.so.6 => /lib/x86_64-linux-gnu/libstdc++.so.6 (0x00007f2)
\tlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x00007f3)
\t/lib64/ld-linux-x86-64.so.2 (0x00007f4)
"""
        self.assertEqual(needed_libraries(output), [Path("/lib/x86_64-linux-gnu/libz.so.1")])
        with self.assertRaisesRegex(PackageError, "libxml2.so.2"):
            needed_libraries("\tlibxml2.so.2 => not found\n")

    def test_every_downloaded_package_is_pinned(self) -> None:
        lines = (PROJECT_ROOT / "packaging" / "linux" / "sysroot.txt").read_text().split("\n")
        for line in filter(None, lines):
            self.assertRegex(line, r"^[0-9a-f]{64} https://archive\.ubuntu\.com/ubuntu/pool/\S+\.deb$")


if __name__ == "__main__":
    unittest.main()
