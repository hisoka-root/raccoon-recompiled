from __future__ import annotations

import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tools import fetch_release_tools


class FetchReleaseToolsTests(unittest.TestCase):
    def test_drops_the_version_folder_and_refuses_a_wrong_hash(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            work = Path(temporary_directory)
            archive = work / "tool.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("tool-1.0/bin/tool.exe", "fixture")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()

            with mock.patch.dict(fetch_release_tools.TOOLS, {"tool": (archive.as_uri(), digest)}):
                fetch_release_tools.fetch("tool", work / "out")
            self.assertTrue((work / "out" / "tool" / "bin" / "tool.exe").is_file())

            with mock.patch.dict(fetch_release_tools.TOOLS, {"tool": (archive.as_uri(), "0" * 64)}):
                with self.assertRaisesRegex(ValueError, "pinned hash"):
                    fetch_release_tools.fetch("tool", work / "bad")
            self.assertFalse((work / "bad" / "tool").exists())


if __name__ == "__main__":
    unittest.main()
