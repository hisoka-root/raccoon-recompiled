from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.package_release import (
    BUILD_KEY_FILES,
    LLVM_PROGRAMS,
    PROGRAM,
    PROJECT_ROOT,
    RUNTIME_FILES,
    SOURCE_FILES,
    PackageError,
    build_key,
    collect_files,
    is_release_sdk_file,
    write_archive,
)


def _touch(*paths: Path) -> None:
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")


def _inputs(work: Path) -> dict[str, Path]:
    project, sdk, llvm, cmake = work / "project", work / "sdk", work / "llvm", work / "cmake"
    for source, _ in SOURCE_FILES:
        _touch(project / source)
    for name in ("README.md", "CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.md",
                 "packaging/recomplauncher/recomplauncher.json",
                 "third_party/rexglue-sdk/thirdparty/excrypt/src/excrypt.h"):
        _touch(project / name)
    _touch(sdk / "bin" / "rexglue.exe", sdk / "licenses" / "LICENSE")
    _touch(*(llvm / "bin" / name for name in LLVM_PROGRAMS))
    _touch(llvm / "lib" / "clang" / "22" / "include" / "stddef.h")
    _touch(cmake / "bin" / "cmake.exe", cmake / "share" / "cmake" / "Modules" / "a.cmake")
    _touch(*(work / "runtime" / name for name in RUNTIME_FILES))
    _touch(work / "tool-licenses" / "LLVM.txt")
    _touch(work / "launcher.exe", work / "version.txt", work / "ninja.exe", work / "xwin.exe")
    return {
        "version_file": work / "version.txt", "launcher": work / "launcher.exe", "sdk": sdk,
        "llvm": llvm, "cmake": cmake, "ninja": work / "ninja.exe", "xwin": work / "xwin.exe",
        "runtime_dir": work / "runtime", "project_root": project,
        "tool_licenses": work / "tool-licenses",
    }


class PackageReleaseTests(unittest.TestCase):
    def test_archive_holds_no_game_or_translated_code(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            work = Path(temporary_directory)
            inputs = _inputs(work)
            _touch(inputs["project_root"] / "generated" / "default" / "recomp.0.cpp")
            _touch(inputs["project_root"] / "default.xex")

            write_archive(collect_files(**inputs), work / "release.zip")
            with zipfile.ZipFile(work / "release.zip") as archive:
                names = set(archive.namelist())

        self.assertIn(PROGRAM, names)
        self.assertIn("build-kit/source/CMakeLists.txt", names)
        self.assertFalse([name for name in names if "generated" in name or name.endswith(".xex")])

    def test_build_key_changes_only_with_the_build_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = Path(temporary_directory)
            names = [source for source, _ in SOURCE_FILES] + list(BUILD_KEY_FILES)
            _touch(*(project / name for name in names), project / "patches" / "0001-a.patch")
            key = build_key(project, "commit")

            _touch(project / "CHANGELOG.md", project / "packaging/recomplauncher/recomplauncher.json")
            (project / names[0]).write_bytes(b"fixture")
            self.assertEqual(build_key(project, "commit"), key)
            self.assertNotEqual(build_key(project, "other commit"), key)
            for name in (names[0], "src/launcher/setup_main.cpp", "patches/0001-a.patch"):
                (project / name).write_bytes(b"changed")
                self.assertNotEqual(build_key(project, "commit"), key, name)
                (project / name).write_bytes(b"fixture")

            (project / names[0]).write_bytes(b"a\r\nb")
            windows_key = build_key(project, "commit")
            (project / names[0]).write_bytes(b"a\nb")
            self.assertEqual(build_key(project, "commit"), windows_key)

    def test_archive_files_are_never_dated_in_the_future(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            work = Path(temporary_directory)
            write_archive(collect_files(**_inputs(work)), work / "release.zip")
            with zipfile.ZipFile(work / "release.zip") as archive:
                dates = {entry.date_time for entry in archive.infolist()}
                program = archive.read(PROGRAM)

        self.assertEqual(dates, {(2000, 1, 1, 0, 0, 0)})
        self.assertEqual(program, b"fixture")

    def test_reports_missing_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            inputs = _inputs(Path(temporary_directory))
            inputs["xwin"].unlink()
            with self.assertRaisesRegex(PackageError, "xwin.exe"):
                collect_files(**inputs)

    def test_debug_sdk_builds_are_left_out(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            work = Path(temporary_directory)
            names = ("rexhid.dll", "rexhidd.dll", "rexhidrd.dll", "rexgpu-xenos-d3d12.dll",
                     "rexbase.pdb", "SDL3sharedTargets-debug.cmake")
            _touch(*(work / name for name in names))
            kept = [name for name in names if is_release_sdk_file(work / name)]

        self.assertEqual(kept, ["rexhid.dll", "rexgpu-xenos-d3d12.dll"])

    def test_launcher_manifest_is_consistent(self) -> None:
        manifest = json.loads(
            (PROJECT_ROOT / "packaging" / "recomplauncher" / "recomplauncher.json").read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(manifest["format"], 1)
        self.assertEqual(manifest["start"]["program"][0], PROGRAM)
        self.assertEqual(manifest["prepare"]["program"][0], PROGRAM)
        for setting in manifest["settings"]:
            # The first choice adds nothing, so the game plays as shipped until changed.
            self.assertEqual(setting["in"], "args")
            self.assertEqual(setting["choices"][0]["args"], [])
        option = manifest["prepare"]["options"][0]
        self.assertTrue(option["required"] and option["license"]["url"].startswith("https://"))


if __name__ == "__main__":
    unittest.main()
