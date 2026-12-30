from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from tools.validate_game_dir import (
    ValidationError,
    collect_manifest,
    find_known_build_match,
    load_known_builds,
)


class ValidateGameDirTests(unittest.TestCase):
    def test_collects_only_metadata_and_hashes_default_executable(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            executable = b"synthetic fixture bytes"
            (root / "default.xex").write_bytes(executable)
            (root / "content.bin").write_bytes(b"fixture")

            manifest = collect_manifest(root)

        self.assertEqual(manifest["default_xex_sha256"], hashlib.sha256(executable).hexdigest())
        self.assertEqual(manifest["file_count"], 2)
        self.assertEqual(manifest["total_size_bytes"], len(executable) + len(b"fixture"))
        self.assertEqual(
            manifest["files"],
            [
                {"path": "content.bin", "size_bytes": len(b"fixture")},
                {"path": "default.xex", "size_bytes": len(executable)},
            ],
        )

    def test_requires_default_executable(self) -> None:
        with (
            tempfile.TemporaryDirectory() as temporary_directory,
            self.assertRaisesRegex(ValidationError, "default.xex is missing"),
        ):
            collect_manifest(Path(temporary_directory))

    def test_empty_known_builds_file_is_valid(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            known_builds = Path(temporary_directory) / "known_builds.toml"
            known_builds.write_text("", encoding="utf-8")

            self.assertEqual(load_known_builds(known_builds), [])

    def test_matches_known_build_by_hash_count_and_total_size(self) -> None:
        manifest = {
            "default_xex_sha256": "a" * 64,
            "file_count": 4,
            "total_size_bytes": 1024,
        }
        builds = [
            {
                "default_xex_sha256": "b" * 64,
                "file_count": 4,
                "total_size_bytes": 1024,
            },
            {
                "default_xex_sha256": "a" * 64,
                "file_count": 4,
                "total_size_bytes": 1024,
            },
        ]

        self.assertEqual(find_known_build_match(manifest, builds), 2)
        self.assertIsNone(find_known_build_match(manifest, builds[:1]))


if __name__ == "__main__":
    unittest.main()
