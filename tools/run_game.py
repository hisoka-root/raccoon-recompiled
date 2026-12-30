#!/usr/bin/env python3
"""Launch the built title from the user's validated ORC_GAME_DIR."""

from __future__ import annotations

import argparse
import os
import shutil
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

# Files the title probes at fixed VFS paths but that some extracted layouts place
# elsewhere. A file is overlaid only when its basename has exactly one match.
VFS_COMPATIBILITY_PATHS = (
    Path("audio/english(us)/init.bnk"),
    Path("audio/english(us)/global.bnk"),
    Path("audio/english(us)/music.bnk"),
    Path("audio/english(us)/media.bnk"),
    Path("dlc/pack1/MapInfo.csv"),
    Path("UI/Textures/shared/controller_xbox_dpaddown_small.xpr"),
    Path("UI/Textures/shared/controller_xbox_dpadleft_small.xpr"),
    Path("UI/Textures/shared/controller_xbox_dpadright_small.xpr"),
)
VFS_COMPATIBILITY_ALIASES = {
    Path("UI/Textures/shared/controller_xbox_dpaddown_small.xpr"): ("dpad", "down"),
    Path("UI/Textures/shared/controller_xbox_dpadleft_small.xpr"): ("dpad", "left"),
    Path("UI/Textures/shared/controller_xbox_dpadright_small.xpr"): ("dpad", "right"),
}
VFS_COMPATIBILITY_SOURCES = {
    Path("audio/english(us)/init.bnk"): Path("audio/init.bnk"),
    Path("audio/english(us)/global.bnk"): Path("audio/global.bnk"),
    Path("audio/english(us)/music.bnk"): Path("audio/music.bnk"),
    Path("audio/english(us)/media.bnk"): Path("audio/media.bnk"),
}


def _configuration_executable(configuration: str) -> Path:
    if sys.platform == "win32":
        preset, executable = "win-amd64", "raccoon_recompiled.exe"
    elif sys.platform == "linux":
        preset, executable = "linux-amd64", "raccoon_recompiled"
    else:
        raise ValidationError("the title runner supports Windows and Linux x64 only")
    return PROJECT_ROOT / "out" / "build" / preset / configuration / executable


def build_launch_command(
    executable: Path, game_root: Path, vfs_overlay: Path | None = None
) -> list[str]:
    command = [str(executable), f"--game_data_root={game_root}"]
    if vfs_overlay is not None:
        command.append(f"--game_vfs_overlay={vfs_overlay}")
    return command


def _prepare_vfs_compatibility_overlay(game_root: Path, executable_dir: Path) -> tuple[Path | None, int]:
    overlay_root = executable_dir / "raccoon_vfs_compat_overlay"
    shutil.rmtree(overlay_root, ignore_errors=True)

    wanted = {path.name.casefold() for path in VFS_COMPATIBILITY_PATHS}
    matches: dict[str, list[Path]] = {name: [] for name in wanted}
    for candidate in game_root.rglob("*"):
        if candidate.is_file() and candidate.name.casefold() in matches:
            matches[candidate.name.casefold()].append(candidate)

    copied = 0
    for guest_path in VFS_COMPATIBILITY_PATHS:
        if (game_root / guest_path).is_file():
            continue
        preferred_source = VFS_COMPATIBILITY_SOURCES.get(guest_path)
        source = game_root / preferred_source if preferred_source is not None else None
        if source is None or not source.is_file():
            candidates = matches[guest_path.name.casefold()]
            source = candidates[0] if len(candidates) == 1 else None
        if source is None:
            alias_tokens = VFS_COMPATIBILITY_ALIASES.get(guest_path)
            if alias_tokens:
                alias_directory = game_root / Path("UI/Textures/shared")
                alias_candidates = [
                    candidate
                    for candidate in alias_directory.iterdir()
                    if candidate.is_file()
                    and candidate.suffix.casefold() == ".xpr"
                    and all(token in candidate.stem.casefold() for token in alias_tokens)
                ]
                source = alias_candidates[0] if len(alias_candidates) == 1 else None
        if source is None:
            continue
        destination = overlay_root / guest_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied += 1

    if copied == 0:
        shutil.rmtree(overlay_root, ignore_errors=True)
        return None, 0
    return overlay_root, copied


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

    try:
        vfs_overlay, relocated_files = _prepare_vfs_compatibility_overlay(
            game_root, executable.parent
        )
    except OSError:
        print("Launch preflight failed while preparing the local VFS overlay.", file=sys.stderr)
        return 2

    command = build_launch_command(executable, game_root, vfs_overlay)
    if relocated_files:
        print(f"Prepared a VFS compatibility overlay for {relocated_files} uniquely located files.")
    print("Starting the ReXGlue title app with the validated local game folder.")
    try:
        return subprocess.run(command, cwd=PROJECT_ROOT, check=False).returncode
    except OSError:
        print("Could not start the selected title executable.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
