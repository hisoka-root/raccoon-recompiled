#!/usr/bin/env python3
"""Zip a Windows Release build for players. Takes files by name, so nothing else gets in."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = PROJECT_ROOT / "out" / "build" / "win-amd64" / "Release"
OUTPUT_DIR = PROJECT_ROOT / "out" / "release"
FFMPEG_DIR = PROJECT_ROOT / "third_party" / "rexglue-sdk" / "thirdparty" / "FFmpeg"
# The commit THIRD_PARTY_NOTICES.md names. The LGPL requires offering exactly the source used.
FFMPEG_COMMIT = "0604b464c7cb4ebc94940cf1f324a3b26b87717c"
SDK_LICENSES = (
    PROJECT_ROOT / "third_party" / "rexglue-sdk" / "out" / "install" / "win-amd64" / "licenses"
)

MODULES = ("EffectJobs", "FractureJobs", "GameJobs", "RenderJobs", "SkinnyJobs")
PROGRAM_FILES = (
    "raccoon_recompiled.exe",
    *(f"raccoon_recompiled_{name}_sh.dll" for name in MODULES),
    "SDL3.dll",
    "TracyClient.dll",
    *(
        f"rex{name}.dll"
        for name in (
            "app", "apu", "apu-sdl3", "base", "filesystem", "gpu", "gpu-xenos-d3d12",
            "gpu-xenos-null", "gpu-xenos-vulkan", "hid", "hid-sdl3", "hid-xinput", "kernel",
            "ppc", "ui", "ui-sdl3", "xam", "xbdm",
        )
    ),
)
# Microsoft Visual C++ runtime files the build imports, shipped beside the program.
RUNTIME_FILES = (
    "msvcp140.dll",
    "msvcp140_atomic_wait.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
)


class PackageError(Exception):
    pass


def collect_files(
    build_dir: Path, runtime_dir: Path, licenses_dir: Path, project_root: Path
) -> list[tuple[Path, str]]:
    """Returns (source, name in the archive) pairs, or raises if any source is missing."""
    files = [(build_dir / name, name) for name in PROGRAM_FILES]
    files += [(runtime_dir / name, name) for name in RUNTIME_FILES]
    files += [
        (project_root / "packaging" / "recomplauncher" / "recomplauncher.json",
         "recomplauncher.json"),
        (project_root / "README.md", "README.md"),
        (project_root / "CHANGELOG.md", "CHANGELOG.md"),
        (project_root / "LICENSE", "LICENSE"),
        (project_root / "THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md"),
    ]
    licenses = sorted(path for path in licenses_dir.rglob("*") if path.is_file())
    if not licenses:
        raise PackageError("the SDK's license folder is missing; run tools/setup_sdk.py")
    files += [
        (path, "licenses/" + path.relative_to(licenses_dir).as_posix()) for path in licenses
    ]
    missing = [name for source, name in files if not source.is_file()]
    if missing:
        raise PackageError("missing files: " + ", ".join(missing))
    return files


def write_archive(files: list[tuple[Path, str]], archive: Path) -> str:
    """Writes the zip and a .sha256 file beside it, and returns the checksum."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
        for source, name in files:
            output.write(source, name)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    checksum = archive.with_name(archive.name + ".sha256")
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="utf-8", newline="\n")
    return digest


def write_ffmpeg_source(archive: Path) -> None:
    """Archives the FFmpeg source that was built, to be uploaded beside the program."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(FFMPEG_DIR), *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    try:
        if git("rev-parse", "HEAD") != FFMPEG_COMMIT or git("status", "--porcelain"):
            raise PackageError("FFmpeg differs from the commit in THIRD_PARTY_NOTICES.md")
        git("archive", "--format=zip", f"--output={archive}", FFMPEG_COMMIT)
    except subprocess.CalledProcessError as error:
        raise PackageError("could not archive the FFmpeg source") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="release version, such as 0.1.0")
    parser.add_argument(
        "--runtime-dir",
        type=Path,
        help="folder with the Visual C++ runtime DLLs; found from a developer prompt by default",
    )
    args = parser.parse_args(argv)
    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        print("The version must look like 0.1.0.", file=sys.stderr)
        return 2
    runtime_dir = args.runtime_dir
    if runtime_dir is None:
        redist = os.environ.get("VCToolsRedistDir")
        found = sorted(Path(redist).glob("x64/Microsoft.VC*.CRT")) if redist else []
        if not found:
            print("Run from a Visual Studio x64 developer prompt, or pass --runtime-dir.",
                  file=sys.stderr)
            return 2
        runtime_dir = found[-1]
    archive = OUTPUT_DIR / f"RaccoonRecompiled-v{args.version}-Windows-x64.zip"
    try:
        files = collect_files(BUILD_DIR, runtime_dir, SDK_LICENSES, PROJECT_ROOT)
        digest = write_archive(files, archive)
        source = OUTPUT_DIR / f"ffmpeg-source-{FFMPEG_COMMIT[:8]}.zip"
        write_ffmpeg_source(source)
    except (PackageError, OSError) as error:
        print(f"Packaging failed: {error}", file=sys.stderr)
        return 1
    print(f"{archive.relative_to(PROJECT_ROOT)}: {len(files)} files, sha256 {digest}")
    print(f"{source.relative_to(PROJECT_ROOT)}: upload this with the release")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
