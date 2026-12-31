from __future__ import annotations

import os
import unittest
from pathlib import Path

from tools.check_release import check_environment


class CheckReleaseTests(unittest.TestCase):
    def test_leaves_out_the_machines_compiler_settings(self) -> None:
        environment = check_environment(
            Path("kit"), Path("microsoft"), {"Path": "msvc", "INCLUDE": "headers", "Lib": "libs", "TEMP": "t"}
        )

        self.assertEqual(set(environment), {"TEMP", "PATH", "LIB"})
        self.assertNotIn("msvc", environment["PATH"].split(os.pathsep))
        self.assertEqual(environment["LIB"], "microsoft")


if __name__ == "__main__":
    unittest.main()
