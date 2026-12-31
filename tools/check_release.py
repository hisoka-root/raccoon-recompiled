#!/usr/bin/env python3
"""Check an unzipped release: its tools run, and can build and link against its SDK.

Needs the release's build-kit folder and the Microsoft libraries laid out as setup downloads
them. No game files. Nothing from this machine's Visual Studio is put on the path.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEARED = ("INCLUDE", "LIB", "LIBPATH", "CL", "_CL_", "LINK", "_LINK_", "CC", "CXX", "CFLAGS",
           "CXXFLAGS", "LDFLAGS", "CPATH", "CMAKE_PREFIX_PATH", "CMAKE_GENERATOR",
           "CMAKE_TOOLCHAIN_FILE")


def check_environment(kit: Path, microsoft: Path, base: dict[str, str]) -> dict[str, str]:
    """The environment setup gives its build, plus the SDK's libraries so the result can run."""
    environment = {
        name: value for name, value in base.items()
        if name.upper() not in (*CLEARED, "PATH")
    }
    windows = Path(base.get("SystemRoot") or base.get("SYSTEMROOT") or r"C:\Windows")
    folders = (kit / "tools" / "llvm" / "bin", kit / "tools" / "cmake" / "bin",
               kit / "tools" / "ninja", kit / "runtime", kit / "sdk" / "bin",
               windows / "System32", windows)
    environment["PATH"] = os.pathsep.join(str(folder) for folder in folders)
    # Stops the linker searching for an installed Visual Studio, as setup does.
    environment["LIB"] = str(microsoft)
    return environment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path, help="the unzipped release's build-kit folder")
    parser.add_argument("microsoft", type=Path, help="the folder setup downloads libraries into")
    args = parser.parse_args(argv)
    kit, microsoft = args.kit.resolve(), args.microsoft.resolve()
    environment = check_environment(kit, microsoft, dict(os.environ))
    cmake = str(kit / "tools" / "cmake" / "bin" / "cmake.exe")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as build:
        commands = [
            [str(kit / "sdk" / "bin" / "rexglue.exe"), "--version"],
            [cmake, "-S", str(PROJECT_ROOT / "packaging" / "check"), "-B", build, "-G", "Ninja",
             "-DCMAKE_BUILD_TYPE=Release",
             f"-DCMAKE_TOOLCHAIN_FILE={(kit / 'source' / 'toolchain.cmake').as_posix()}",
             f"-DORC_KIT={kit.as_posix()}",
             f"-DORC_TOOLS_DIR={(kit / 'tools').as_posix()}",
             f"-DORC_MS_ROOT={microsoft.as_posix()}",
             f"-DCMAKE_PREFIX_PATH={(kit / 'sdk').as_posix()}"],
            [cmake, "--build", build],
            [str(Path(build) / "orc_release_check.exe")],
        ]
        for command in commands:
            print("> " + Path(command[0]).name, flush=True)
            code = subprocess.run(command, env=environment, check=False).returncode
            if code != 0:
                print(f"The release check failed with exit code {code}.", file=sys.stderr)
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
