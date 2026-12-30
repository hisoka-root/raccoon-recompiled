#!/usr/bin/env python3
"""Validate a user-supplied game folder using metadata only."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KNOWN_BUILDS_PATH = PROJECT_ROOT / "known_builds.toml"
REPORT_PATH = PROJECT_ROOT / "build" / "reports" / "game-folder-manifest.json"
HASH_CHUNK_SIZE = 1024 * 1024


class ValidationError(Exception):
    """An expected input or metadata validation failure."""


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as file:
            for chunk in iter(lambda: file.read(HASH_CHUNK_SIZE), b""):
                digest.update(chunk)
    except OSError as error:
        raise ValidationError("could not read default.xex") from error
    return digest.hexdigest()


def collect_manifest(game_root: Path) -> dict[str, Any]:
    try:
        root = game_root.expanduser().resolve(strict=True)
    except OSError as error:
        raise ValidationError("ORC_GAME_DIR does not point to an accessible folder") from error

    if not root.is_dir():
        raise ValidationError("ORC_GAME_DIR does not point to a folder")

    xex_path = root / "default.xex"
    if xex_path.is_symlink():
        raise ValidationError("symbolic links are not supported in the game folder")
    if not xex_path.is_file():
        raise ValidationError("default.xex is missing")

    files: list[dict[str, int | str]] = []
    try:
        for path in root.rglob("*"):
            if path.is_symlink():
                raise ValidationError("symbolic links are not supported in the game folder")
            if path.is_file():
                files.append(
                    {
                        "path": path.relative_to(root).as_posix(),
                        "size_bytes": path.stat().st_size,
                    }
                )
    except ValidationError:
        raise
    except OSError as error:
        raise ValidationError("could not enumerate the game folder") from error

    files.sort(key=lambda item: str(item["path"]))
    total_size_bytes = sum(int(item["size_bytes"]) for item in files)
    return {
        "default_xex_sha256": _hash_file(xex_path),
        "file_count": len(files),
        "total_size_bytes": total_size_bytes,
        "files": files,
    }


def load_known_builds(path: Path = KNOWN_BUILDS_PATH) -> list[dict[str, Any]]:
    try:
        with path.open("rb") as file:
            document = tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ValidationError("could not read known_builds.toml") from error

    builds = document.get("build", [])
    if not isinstance(builds, list):
        raise ValidationError("known_builds.toml must use [[build]] entries")

    for build in builds:
        if not isinstance(build, dict):
            raise ValidationError("known_builds.toml contains an invalid build entry")
        digest = build.get("default_xex_sha256")
        file_count = build.get("file_count")
        total_size_bytes = build.get("total_size_bytes")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-fA-F]{64}", digest) is None:
            raise ValidationError("known_builds.toml contains an invalid SHA-256 value")
        if type(file_count) is not int or file_count < 0:
            raise ValidationError("known_builds.toml contains an invalid file_count")
        if type(total_size_bytes) is not int or total_size_bytes < 0:
            raise ValidationError("known_builds.toml contains an invalid total_size_bytes")

    return builds


def find_known_build_match(
    manifest: dict[str, Any], builds: list[dict[str, Any]]
) -> int | None:
    for index, build in enumerate(builds, start=1):
        if (
            build["default_xex_sha256"].lower() == manifest["default_xex_sha256"]
            and build["file_count"] == manifest["file_count"]
            and build["total_size_bytes"] == manifest["total_size_bytes"]
        ):
            return index
    return None


def write_manifest(manifest: dict[str, Any], path: Path = REPORT_PATH) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = path.with_suffix(path.suffix + ".tmp")
        temporary_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(path)
    except OSError as error:
        raise ValidationError("could not write the local manifest under build/reports") from error


def main() -> int:
    game_dir = os.environ.get("ORC_GAME_DIR")
    if not game_dir:
        print(
            "ORC_GAME_DIR is unset; set it locally to your already-extracted game folder.",
            file=sys.stderr,
        )
        return 2

    try:
        manifest = collect_manifest(Path(game_dir))
        builds = load_known_builds()
        write_manifest(manifest)
    except ValidationError as error:
        print(f"Validation failed: {error}", file=sys.stderr)
        return 1

    print(f"default.xex SHA-256: {manifest['default_xex_sha256']}")
    print(f"File count: {manifest['file_count']}")
    print(f"Total size: {manifest['total_size_bytes']} bytes")
    print("Local manifest: build/reports/game-folder-manifest.json")

    if not builds:
        print("Known-build comparison: skipped (known_builds.toml is empty)")
        return 0

    match = find_known_build_match(manifest, builds)
    if match is None:
        print(f"Known-build comparison: no match among {len(builds)} record(s)")
        return 1

    print(f"Known-build comparison: matched record {match}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
