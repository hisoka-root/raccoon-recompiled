#!/usr/bin/env python3
"""Check a Linux release: it unpacks and starts, and its tools can build and link against its SDK.

Downloads Ubuntu's libraries as setup does. No game files.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def check_environment(kit: Path, base: dict[str, str]) -> dict[str, str]:
    """The environment setup gives its build, plus the SDK's libraries so the result can run."""
    environment = {name: base[name] for name in ("HOME", "TMPDIR", "LANG") if name in base}
    environment["PATH"] = os.pathsep.join(str(folder) for folder in (
        kit / "tools" / "llvm" / "bin", kit / "tools" / "cmake" / "bin", kit / "tools" / "ninja",
        Path("/usr/bin"), Path("/bin")))
    environment["LD_LIBRARY_PATH"] = os.pathsep.join(str(folder) for folder in (
        kit / "tools" / "lib", kit / "runtime", kit / "sdk" / "lib"))
    return environment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("appimage", type=Path, help="the built AppImage")
    args = parser.parse_args(argv)
    appimage = args.appimage.resolve()
    appimage.chmod(0o755)
    # A space in the folder name, as a player's folder may have.
    with tempfile.TemporaryDirectory(prefix="rr check ") as temporary_directory:
        work = Path(temporary_directory)
        subprocess.run([str(appimage), "--appimage-extract"], cwd=work, check=True,
                       stdout=subprocess.DEVNULL)
        unpacked = work / "squashfs-root"
        kit = unpacked / "build-kit"
        environment = check_environment(kit, dict(os.environ))

        # Setup has to start, and to refuse a folder that is not the game.
        empty = work / "empty"
        empty.mkdir()
        code = subprocess.run(
            [str(unpacked / "AppRun"), "--prepare", f"--game_data_root={empty}"],
            check=False).returncode
        if code != 3:
            print(f"Setup returned {code} for an empty game folder, not 3.", file=sys.stderr)
            return 1

        cmake = str(kit / "tools" / "cmake" / "bin" / "cmake")
        sysroot = work / "sysroot"
        build = work / "build"
        commands = [
            [str(kit / "sdk" / "bin" / "rexglue"), "--version"],
            [cmake, f"-DORC_KIT={kit}", f"-DORC_SYSROOT={sysroot}", "-P",
             str(kit / "source" / "fetch_sysroot.cmake")],
            [cmake, "-S", str(PROJECT_ROOT / "packaging" / "check"), "-B", str(build), "-G", "Ninja",
             "-DCMAKE_BUILD_TYPE=Release",
             f"-DCMAKE_TOOLCHAIN_FILE={kit / 'source' / 'toolchain-linux.cmake'}",
             f"-DORC_TOOLS_DIR={kit / 'tools'}", f"-DORC_SYSROOT={sysroot}",
             f"-DCMAKE_PREFIX_PATH={kit / 'sdk'}", f"-DORC_KIT={kit}"],
            [cmake, "--build", str(build), "--verbose"],
            [str(build / "orc_release_check")],
        ]
        for command in commands:
            print("> " + Path(command[0]).name, flush=True)
            code = subprocess.run(command, env=environment, check=False).returncode
            if code != 0:
                print(f"The release check failed with exit code {code}.", file=sys.stderr)
                return 1
    print("The release check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
