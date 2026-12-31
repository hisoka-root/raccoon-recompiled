#!/usr/bin/env python3
"""Download the pinned build tools that go into a release, and check each against its hash.

The release workflow runs this on GitHub's machines. The tools end up in <out>/<name>/.
"""

from __future__ import annotations

import argparse
import hashlib
import re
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

LINUX_TOOLS = {
    "llvm": (
        "https://github.com/llvm/llvm-project/releases/download/llvmorg-22.1.3/LLVM-22.1.3-Linux-X64.tar.xz",
        "6e776c396895837a168a36d13e0b0e4552680eda58d8dab6aa5fb75e2c3d13ea",
    ),
    "cmake": (
        "https://github.com/Kitware/CMake/releases/download/v4.5.1/cmake-4.5.1-linux-x86_64.tar.gz",
        "83b71181fb62b4fe8f26067a9321448572e7a43bd04ff6c7f54a24c33698f16d",
    ),
    "ninja": (
        "https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-linux.zip",
        "5749cbc4e668273514150a80e387a957f933c6ed3f5f11e03fb30955e2bbead6",
    ),
    "appimagetool": (
        "https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage",
        "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0",
    ),
    "appimage-runtime": (
        "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64",
        "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d",
    ),
}
# The LLVM release for Linux unpacks to many gigabytes; only these parts go into a release.
LINUX_LLVM_FOLDERS = ("lib/clang/",)
LINUX_LLVM_PROGRAMS = ("clang", "clang++", "lld", "ld.lld", "llvm-ar", "llvm-ranlib")

# The tools' license texts, which the release has to carry.
_RAW = "https://raw.githubusercontent.com/"
LICENSES = {
    "LLVM.txt": _RAW + "llvm/llvm-project/llvmorg-22.1.3/llvm/LICENSE.TXT",
    "CMake.txt": _RAW + "Kitware/CMake/v4.5.1/LICENSE.rst",
    "Ninja.txt": _RAW + "ninja-build/ninja/v1.13.2/COPYING",
    "xwin.txt": _RAW + "Jake-Shadle/xwin/0.10.0/LICENSE-MIT",
}


# The start of every AppImage is this project's runtime.
LINUX_LICENSES = {
    "AppImage-runtime.txt": _RAW + "AppImage/type2-runtime/20251108/LICENSE",
}


def fetch_licenses(out: Path, platform: str) -> None:
    folder = out / "licenses"
    folder.mkdir(parents=True, exist_ok=True)
    licenses = dict(LICENSES)
    if platform == "linux":
        del licenses["xwin.txt"]
        licenses.update(LINUX_LICENSES)
    for name, address in licenses.items():
        with urllib.request.urlopen(address) as response:
            (folder / name).write_bytes(response.read())


def wanted_llvm_member(name: str) -> bool:
    """Whether a path in the Linux LLVM archive, without its top folder, is needed."""
    relative = name.partition("/")[2]
    if relative.startswith(LINUX_LLVM_FOLDERS):
        return True
    program = relative.removeprefix("bin/")
    if program == relative:
        return False
    # clang is a link to clang-<version>.
    return program in LINUX_LLVM_PROGRAMS or re.fullmatch(r"clang-\d+", program) is not None


def fetch(name: str, out: Path, tools: dict[str, tuple[str, str]] = TOOLS) -> None:
    address, expected = tools[name]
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
            # Python's zip reader drops the permission bits that let a program run.
            for entry in bundle.infolist():
                if entry.external_attr >> 16 & 0o111:
                    (target / entry.filename).chmod(0o755)
    elif archive.name.endswith((".tar.gz", ".tar.xz")):
        with tarfile.open(archive) as bundle:
            members = None
            if tools is LINUX_TOOLS and name == "llvm":
                members = (item for item in bundle if wanted_llvm_member(item.name))
            bundle.extractall(target, members=members, filter="data")
        archive.unlink()
    else:
        # A program on its own.
        target.mkdir(parents=True, exist_ok=True)
        archive.replace(target / archive.name)
        (target / archive.name).chmod(0o755)
        return
    # Most archives hold one folder named after the version; drop that level.
    entries = list(target.iterdir())
    if len(entries) == 1 and entries[0].is_dir():
        for child in entries[0].iterdir():
            child.rename(target / child.name)
        entries[0].rmdir()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="folder to create the tools in")
    parser.add_argument("--platform", choices=("windows", "linux"), default="windows",
                        help="which release the tools are for")
    args = parser.parse_args(argv)
    tools = LINUX_TOOLS if args.platform == "linux" else TOOLS
    try:
        for name in tools:
            print(f"fetching {name}", flush=True)
            fetch(name, args.out, tools)
        fetch_licenses(args.out, args.platform)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
