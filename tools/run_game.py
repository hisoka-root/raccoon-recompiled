#!/usr/bin/env python3
"""Launch the built title from the user's validated ORC_GAME_DIR."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

if __package__:
    from .validate_game_dir import (
        ValidationError,
        collect_manifest,
        find_known_build_match,
        load_known_builds,
    )
else:
    from validate_game_dir import (
        ValidationError,
        collect_manifest,
        find_known_build_match,
        load_known_builds,
    )

PROJECT_ROOT = Path(__file__).resolve().parents[1]

def _configuration_executable(configuration: str) -> Path:
    if sys.platform == "win32":
        preset, executable = "win-amd64", "raccoon_recompiled.exe"
    elif sys.platform == "linux":
        preset, executable = "linux-amd64", "raccoon_recompiled"
    else:
        raise ValidationError("the title runner supports Windows and Linux x64 only")
    return PROJECT_ROOT / "out" / "build" / preset / configuration / executable


def build_launch_command(executable: Path, game_root: Path) -> list[str]:
    return [str(executable), f"--game_data_root={game_root}"]


def _prepare_launch(configuration: str) -> tuple[Path, Path]:
    game_dir = os.environ.get("ORC_GAME_DIR")
    if not game_dir:
        raise ValidationError("ORC_GAME_DIR is unset")
    game_root = Path(game_dir).expanduser().resolve(strict=True)
    metadata = collect_manifest(game_root)
    if find_known_build_match(metadata, load_known_builds()) is None:
        raise ValidationError("game folder does not match the known-build metadata")

    executable = _configuration_executable(configuration)
    if not executable.is_file():
        raise ValidationError(
            f"{configuration} title executable is missing; build the matching platform preset"
        )
    return executable, game_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        choices=("Release", "RelWithDebInfo"),
        default="Release",
        help="CMake configuration to launch (default: Release)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate the local game folder and selected executable without launching",
    )
    args = parser.parse_args(argv)

    try:
        executable, game_root = _prepare_launch(args.config)
    except ValidationError as error:
        print(f"Launch preflight failed: {error}", file=sys.stderr)
        return 2
    except OSError:
        print("Launch preflight failed: ORC_GAME_DIR is not accessible.", file=sys.stderr)
        return 2

    if args.dry_run:
        print("Launch preflight passed; run without --dry-run to start the title.")
        return 0

    command = build_launch_command(executable, game_root)
    print("Starting the ReXGlue title app with the validated local game folder.")
    try:
        return subprocess.run(command, cwd=PROJECT_ROOT, check=False).returncode
    except OSError:
        print("Could not start the selected title executable.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
