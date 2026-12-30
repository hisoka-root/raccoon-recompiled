#!/usr/bin/env python3
"""Build and package a release on a machine that holds the game files.

Usage: tools\\build_release.cmd 0.1.0, with ORC_GAME_DIR set. Each step writes to its own log in
out/release-logs. Compiler messages there can quote generated code, so do not share the logs.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = PROJECT_ROOT / "out" / "release-logs"
PRESET = "win-amd64"


def steps(version: str) -> list[tuple[str, list[str]]]:
    python = sys.executable
    return [
        ("setup-sdk", [python, "tools/setup_sdk.py"]),
        ("codegen", [python, "tools/codegen.py"]),
        ("configure", ["cmake", "--preset", PRESET]),
        ("build", ["cmake", "--build", "--preset", f"{PRESET}-release"]),
        ("test", ["ctest", "--test-dir", f"out/build/{PRESET}", "-C", "Release",
                  "-R", "^(game_folder|runtime_smoke)$", "--no-tests=error"]),
        ("package", [python, "tools/package_release.py", version]),
    ]


def run_steps(todo: list[tuple[str, list[str]]], log_dir: Path) -> int:
    log_dir.mkdir(parents=True, exist_ok=True)
    for name, command in todo:
        print(f"{name}: running", flush=True)
        log = log_dir / f"{name}.log"
        with log.open("wb") as output:
            code = subprocess.run(
                command, cwd=PROJECT_ROOT, stdout=output, stderr=subprocess.STDOUT, check=False
            ).returncode
        if code != 0:
            print(f"{name}: failed with exit code {code}. Read out/release-logs/{name}.log.", flush=True)
            return 1
        print(f"{name}: done", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 1 or not re.fullmatch(r"\d+\.\d+\.\d+", arguments[0]):
        print("Give the release version, such as 0.1.0.", file=sys.stderr)
        return 2
    if not os.environ.get("ORC_GAME_DIR"):
        print("ORC_GAME_DIR is unset.", file=sys.stderr)
        return 2
    return run_steps(steps(arguments[0]), LOG_DIR)


if __name__ == "__main__":
    raise SystemExit(main())
