from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.package_release import (
    PROGRAM_FILES,
    PROJECT_ROOT,
    RUNTIME_FILES,
    PackageError,
    collect_files,
    write_archive,
)


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fixture")


class PackageReleaseTests(unittest.TestCase):
    def test_archive_holds_only_named_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            work = Path(temporary_directory)
            build, runtime, licenses = work / "build", work / "runtime", work / "licenses"
            for name in PROGRAM_FILES:
                _touch(build / name)
            for name in RUNTIME_FILES:
                _touch(runtime / name)
            _touch(licenses / "LICENSE")
            _touch(build / "user" / "vfs_compat_overlay" / "audio.bnk")
            _touch(build / "default.xex")

            files = collect_files(build, runtime, licenses, PROJECT_ROOT)
            write_archive(files, work / "release.zip")
            with zipfile.ZipFile(work / "release.zip") as archive:
                names = set(archive.namelist())

        expected = {*PROGRAM_FILES, *RUNTIME_FILES, "recomplauncher.json", "README.md", "CHANGELOG.md",
                    "LICENSE", "THIRD_PARTY_NOTICES.md",
                    "licenses/LICENSE"}
        self.assertEqual(names, expected)

    def test_reports_missing_program_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            work = Path(temporary_directory)
            _touch(work / "licenses" / "LICENSE")
            with self.assertRaisesRegex(PackageError, "raccoon_recompiled.exe"):
                collect_files(work, work, work / "licenses", PROJECT_ROOT)

    def test_launcher_manifest_is_valid_json(self) -> None:
        manifest = json.loads(
            (PROJECT_ROOT / "packaging" / "recomplauncher" / "recomplauncher.json").read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(manifest["format"], 1)
        self.assertIn(manifest["start"]["program"][0], PROGRAM_FILES)


if __name__ == "__main__":
    unittest.main()
