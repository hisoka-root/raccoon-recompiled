#!/usr/bin/env python3
"""Apply this project's patches to the exact pinned ReXGlue checkout."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SDK_ROOT = PROJECT_ROOT / "third_party" / "rexglue-sdk"
PATCH_DIR = PROJECT_ROOT / "patches"
EXPECTED_SDK_COMMIT = "0a5135fadf3befbf7782a7417cef68c730c5b443"
WHITESPACE_FLAGS = ["--ignore-space-change", "--ignore-whitespace"]


def _git(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=SDK_ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def main() -> int:
    if not (SDK_ROOT / "CMakeLists.txt").is_file():
        print("ReXGlue submodule is not initialized.", file=sys.stderr)
        return 2

    revision = _git(["rev-parse", "HEAD"])
    if revision.returncode != 0 or revision.stdout.strip() != EXPECTED_SDK_COMMIT:
        print("ReXGlue checkout does not match the pinned v0.15.0 commit.", file=sys.stderr)
        return 2

    patches = sorted(PATCH_DIR.glob("*.patch"))
    for patch in patches:
        patch_path = str(patch.resolve())
        check = _git(["apply", "--check", *WHITESPACE_FLAGS, patch_path])
        if check.returncode == 0:
            applied = _git(["apply", *WHITESPACE_FLAGS, patch_path])
            if applied.returncode != 0:
                print(f"Failed to apply SDK patch {patch.name}.", file=sys.stderr)
                return 1
            print(f"Applied SDK patch: {patch.name}")
            continue

        reverse_check = _git(
            ["apply", "--reverse", "--check", *WHITESPACE_FLAGS, patch_path]
        )
        if reverse_check.returncode == 0:
            print(f"SDK patch already applied: {patch.name}")
            continue

        print(f"SDK patch does not apply cleanly: {patch.name}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
