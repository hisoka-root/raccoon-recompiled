from __future__ import annotations

import unittest
from pathlib import Path

from tools.run_game import build_launch_command


class RunGameTests(unittest.TestCase):
    def test_passes_game_root_through_verified_rexglue_flag(self) -> None:
        executable = Path("out/build/win-amd64/Release/raccoon_recompiled.exe")
        game_root = Path("test-game")

        self.assertEqual(
            build_launch_command(executable, game_root),
            [str(executable), f"--game_data_root={game_root}"],
        )


if __name__ == "__main__":
    unittest.main()
