from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

from tools.build_release import run_steps


class BuildReleaseTests(unittest.TestCase):
    def test_step_output_stays_in_the_log_and_failure_stops(self) -> None:
        printed = io.StringIO()
        with tempfile.TemporaryDirectory() as temporary_directory:
            logs = Path(temporary_directory)
            steps = [
                ("noisy", [sys.executable, "-c", "print('private'); raise SystemExit(3)"]),
                ("never", [sys.executable, "-c", "pass"]),
            ]
            with contextlib.redirect_stdout(printed):
                result = run_steps(steps, logs)

            self.assertIn("private", (logs / "noisy.log").read_text())
            self.assertFalse((logs / "never.log").exists())
        self.assertEqual(result, 1)
        self.assertNotIn("private", printed.getvalue())


if __name__ == "__main__":
    unittest.main()
