#!/usr/bin/env python3
"""Download the pinned build tools that go into a release, and check each against its hash.

The release workflow runs this on GitHub's machines. The tools end up in <out>/<name>/.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

# name: (address, SHA-256), from each project's GitHub release.
TOOLS = {
    "llvm": (
        "https://github.com/llvm/llvm-project/releases/download/llvmorg-22.1.3/clang%2Bllvm-22.1.3-x86_64-pc-windows-msvc.tar.xz",
        "f2d7d200f72c83880aa2c1c00f6b6a67d0ea607ea663dafbd0cb2db6e2819ed0",
    ),
    "cmake": (
        "https://github.com/Kitware/CMake/releases/download/v4.5.1/cmake-4.5.1-windows-x86_64.zip",
        "bfe6eadb245dc8213e0d3feea316b520cb2aae92f5667ffd76059ba6b05c430c",
    ),
    "ninja": (
        "https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-win.zip",
        "07fc8261b42b20e71d1720b39068c2e14ffcee6396b76fb7a795fb460b78dc65",
    ),
    "xwin": (
        "https://github.com/Jake-Shadle/xwin/releases/download/0.10.0/xwin-0.10.0-x86_64-pc-windows-msvc.tar.gz",
        "96e83665ef5c1406aabd0be603a8d08e67e604f36fda630b6807ee948a614e26",
    ),
}

# The tools' license texts, which the release has to carry.
_RAW = "https://raw.githubusercontent.com/"
LICENSES = {
    "LLVM.txt": _RAW + "llvm/llvm-project/llvmorg-22.1.3/llvm/LICENSE.TXT",
    "CMake.txt": _RAW + "Kitware/CMake/v4.5.1/LICENSE.rst",
    "Ninja.txt": _RAW + "ninja-build/ninja/v1.13.2/COPYING",
    "xwin.txt": _RAW + "Jake-Shadle/xwin/0.10.0/LICENSE-MIT",
}


def fetch_licenses(out: Path) -> None:
    folder = out / "licenses"
    folder.mkdir(parents=True, exist_ok=True)
    for name, address in LICENSES.items():
        with urllib.request.urlopen(address) as response:
            (folder / name).write_bytes(response.read())


def fetch(name: str, out: Path) -> None:
    address, expected = TOOLS[name]
    archive = out / "downloads" / address.rsplit("/", 1)[1]
    archive.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(address) as response, archive.open("wb") as file:
        shutil.copyfileobj(response, file)
    with archive.open("rb") as file:
        actual = hashlib.file_digest(file, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"{name}: the download does not match its pinned hash")

    target = out / name
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(target)
    else:
        with tarfile.open(archive) as bundle:
            bundle.extractall(target, filter="data")
    # Most archives hold one folder named after the version; drop that level.
    entries = list(target.iterdir())
    if len(entries) == 1 and entries[0].is_dir():
        for child in entries[0].iterdir():
            child.rename(target / child.name)
        entries[0].rmdir()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="folder to create the tools in")
    args = parser.parse_args(argv)
    try:
        for name in TOOLS:
            print(f"fetching {name}", flush=True)
            fetch(name, args.out)
        fetch_licenses(args.out)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
