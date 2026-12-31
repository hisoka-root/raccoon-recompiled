#!/usr/bin/env python3
"""Initialize, patch, build, and install the pinned ReXGlue SDK."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SDK_ROOT = PROJECT_ROOT / "third_party" / "rexglue-sdk"
PATCH_TOOL = PROJECT_ROOT / "tools" / "apply_sdk_patches.py"
EXPECTED_SDK_VERSION = "0.15.0"


def _run(command: list[str], cwd: Path) -> bool:
    try:
        return subprocess.run(command, cwd=cwd, check=False).returncode == 0
    except OSError:
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", help="install one configuration, such as Release")
    args = parser.parse_args(argv)
    config = ["--config", args.config] if args.config else []

    if os.name == "nt":
        preset = "win-amd64"
        required_tools = ("git", "cmake", "ninja", "clang", "clang++")
        cli_name = "rexglue.exe"
    elif sys.platform == "linux":
        preset = "linux-amd64"
        required_tools = ("git", "cmake", "ninja", "clang-20", "clang++-20")
        cli_name = "rexglue"
    else:
        print("SDK setup supports Windows and Linux x64 only.", file=sys.stderr)
        return 2

    missing = [tool for tool in required_tools if shutil.which(tool) is None]
    if missing:
        print("Missing SDK tools: " + ", ".join(missing), file=sys.stderr)
        return 2

    if not _run(["git", "submodule", "update", "--init", "--recursive"], SDK_ROOT):
        print("Could not initialize the pinned SDK's recursive submodules.", file=sys.stderr)
        return 1
    if not _run([sys.executable, str(PATCH_TOOL)], PROJECT_ROOT):
        return 1
    configure = ["cmake", "--preset", preset]
    # Linux: keeps clang on one GCC's headers instead of the newest installed. The SDK reads this
    # only as a CMake variable (third_party/rexglue-sdk/CMakeLists.txt).
    gcc_dir = os.environ.get("REXGLUE_GCC_INSTALL_DIR")
    if gcc_dir and preset.startswith("linux"):
        configure.append(f"-DREXGLUE_GCC_INSTALL_DIR={gcc_dir}")
    # The SDK's Linux preset asks for "clang", which LLVM's Ubuntu packages only install with the
    # version on the end.
    if preset.startswith("linux"):
        configure += ["-DCMAKE_C_COMPILER=clang-20", "-DCMAKE_CXX_COMPILER=clang++-20"]
    if not _run(configure, SDK_ROOT):
        print("SDK configure failed.", file=sys.stderr)
        return 1
    if not _run(
        ["cmake", "--build", f"out/build/{preset}", *config, "--target", "install", "--parallel"],
        SDK_ROOT,
    ):
        print("SDK build/install failed.", file=sys.stderr)
        return 1

    cli = SDK_ROOT / "out" / "install" / preset / "bin" / cli_name
    try:
        result = subprocess.run(
            [str(cli), "--version"],
            cwd=PROJECT_ROOT,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        result = None

    version = result.stdout.splitlines()[0].strip() if result and result.stdout else ""
    if result is None or result.returncode != 0 or version != EXPECTED_SDK_VERSION:
        print("Installed ReXGlue CLI did not verify as v0.15.0.", file=sys.stderr)
        return 1

    print(f"ReXGlue SDK {version} installed for {preset}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
