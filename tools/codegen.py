#!/usr/bin/env python3
"""Run pinned ReXGlue codegen and retain only a scrubbed summary."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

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
SDK_ROOT = PROJECT_ROOT / "third_party" / "rexglue-sdk"
TEMPLATE_PATH = PROJECT_ROOT / "config" / "raccoon_manifest.toml.in"
ADDRESSES_PATH = PROJECT_ROOT / "config" / "addresses_base.toml"
MANIFEST_PATH = PROJECT_ROOT / "raccoon_recompiled_manifest.toml"
SUMMARY_PATH = PROJECT_ROOT / "build" / "reports" / "codegen-summary.json"
EXPECTED_SDK_VERSION = "0.15.0"

# Separate XEX DLL modules the title loads beside default.xex. Their guest path is
# normalized by the SDK to a bare, lower-cased file name, so the manifest uses the
# `game:` prefix form (see third_party/rexglue-sdk/src/base/path.cpp NormalizeGuestPath).
SIDE_MODULES = [
    "EffectJobs_sh.xex",
    "RenderJobs_sh.xex",
    "GameJobs_sh.xex",
    "SkinnyJobs_sh.xex",
    "FractureJobs_sh.xex",
]

ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
FUNCTION_COUNT = re.compile(r"Analyze: (\d+) total functions after vtable scan")
CODEGEN_SUMMARY = re.compile(
    r"Codegen summary: (\d+) written, (\d+) unchanged, (\d+) deleted, "
    r"(\d+) module\(s\) up to date"
)
VALIDATION_SUMMARY = re.compile(r"Validation failed: (\d+) unresolved calls?, (\d+) millicode errors?")
ANALYSIS_CATEGORY_COUNT = re.compile(r"(UnresolvedCall|Millicode) \((\d+)\):")
TOTAL_ANALYSIS_ERRORS = re.compile(r"Total: (\d+) errors")
UNRESOLVED_BRANCH_PAIR = re.compile(
    r"Unresolved conditional branch to 0x([0-9A-Fa-f]{8}) from 0x([0-9A-Fa-f]{8})"
)
UNRESOLVED_FUNCTION_PAIR = re.compile(
    r"Unresolved function 0x([0-9A-Fa-f]{8}) from 0x([0-9A-Fa-f]{8})", re.IGNORECASE
)
ANALYSIS_ERROR_PAIR = re.compile(
    r"^\s*0x([0-9A-Fa-f]{8}) from 0x([0-9A-Fa-f]{8}):\s+(bl|b) "
    r"0x([0-9A-Fa-f]{8}) from 0x([0-9A-Fa-f]{8})\b",
    re.IGNORECASE,
)
BRANCH_OUTSIDE_FUNCTION_PAIR = re.compile(
    r"\b[\w.+-]+\s+at\s+([0-9A-Fa-f]{8})\s+branches outside function to\s+([0-9A-Fa-f]{8})",
    re.IGNORECASE,
)
STACK_SETTER_UNIQUE_LR = re.compile(
    r"KeSetStackUniqueLR n=\d+ lr=([0-9A-Fa-f]{8})", re.IGNORECASE
)
REENTER_TARGET = re.compile(r"ReenterTarget n=\d+ address=([0-9A-Fa-f]{8})", re.IGNORECASE)
REPEATED_STATES = re.compile(
    r"repeated_states=((?:0x[0-9A-Fa-f]{8}@0x[0-9A-Fa-f]{8}:\d+,?)+)", re.IGNORECASE
)
STATE_TAIL = re.compile(
    r"state_tail=((?:0x[0-9A-Fa-f]{8}@0x[0-9A-Fa-f]{8},?)+)", re.IGNORECASE
)

UNDECODABLE_INSTRUCTION = re.compile(
    r"Unable to decode instruction ([0-9A-Fa-f]+) at ([0-9A-Fa-f]+)"
)
FAILURE_SUMMARY = re.compile(r"\bFailed:\s*(.*)", re.IGNORECASE)


class CodegenDriverError(Exception):
    """An expected preflight, SDK, or invocation failure."""


def _new_summary() -> dict[str, Any]:
    return {
        "sdk_version": None,
        "status": "preflight_failed",
        "exit_code": None,
        "default_xex_sha256": None,
        "file_count": None,
        "total_size_bytes": None,
        "known_build_record": None,
        "function_count": None,
        "unresolved_branches": 0,
        "unresolved_branch_sites": [],
        "unresolved_call_sites": [],
        "unresolved_calls": 0,
        "millicode_errors": 0,
        "analysis_errors_total": 0,
        "warnings_by_category": {},
        "decode_warning_families": {},
        "generated_files": {
            "written": None,
            "unchanged": None,
            "deleted": None,
            "modules_up_to_date": None,
        },
        "failure_category": None,
        "failure_markers": [],
    }


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _relative_posix(path: Path, base: Path) -> str:
    try:
        return Path(os.path.relpath(path, base)).as_posix()
    except ValueError as error:
        raise CodegenDriverError("game folder and project must be on the same volume") from error


def _verify_sdk_patch() -> None:
    register_source = SDK_ROOT / "src" / "codegen" / "phase_register.cpp"
    graph_source = SDK_ROOT / "src" / "codegen" / "function_graph.cpp"
    try:
        register_text = register_source.read_text(encoding="utf-8")
        graph_text = graph_source.read_text(encoding="utf-8")
    except OSError as error:
        raise CodegenDriverError("could not verify the required SDK patches") from error
    patched = (
        "fn.length != extended_vmx_run_length" in register_text
        and "state.millicode_runs.insert(position, run);" in register_text
        and "SynthesizeVMX128MillicodeInstruction(*this, data, block_base, insn);" in graph_text
    )
    if not patched:
        raise CodegenDriverError("run python tools/setup_sdk.py before codegen")


def _module_folder_name(file_name: str) -> str:
    stem = Path(file_name).stem
    return stem.lower().replace(".", "_").replace(" ", "_")














def _write_manifest(game_root: Path) -> None:
    try:
        manifest_directory = PROJECT_ROOT.resolve()
        game_root_relative = _relative_posix(game_root, manifest_directory)
        entrypoint_relative = _relative_posix(game_root / "default.xex", manifest_directory)
        output_relative = _relative_posix(PROJECT_ROOT / "generated" / "default", manifest_directory)
        hook_source_relative = _relative_posix(PROJECT_ROOT / "src", manifest_directory)
        module_blocks = []
        for file_name in SIDE_MODULES:
            module_source = game_root / file_name
            if not module_source.is_file():
                raise CodegenDriverError(f"missing DLL module in game root: {file_name}")
            module_folder = _module_folder_name(file_name)
            module_blocks.append(
                "[[modules]]\n"
                f"file_path = {_toml_string(_relative_posix(module_source, manifest_directory))}\n"
                f"guest_path = {_toml_string('game:/' + file_name)}\n"
                f"out_directory_path = "
                f"{_toml_string(_relative_posix(PROJECT_ROOT / 'generated' / module_folder, manifest_directory))}\n"
            )
        template = TEMPLATE_PATH.read_text(encoding="utf-8")
        replacements = {
            "@GAME_ROOT@": _toml_string(game_root_relative),
            "@HOOK_SOURCE@": _toml_string(hook_source_relative),
            "@ENTRYPOINT@": _toml_string(entrypoint_relative),
            "@OUTPUT_DIRECTORY@": _toml_string(output_relative),
            "@ADDRESSES@": ADDRESSES_PATH.read_text(encoding="utf-8"),
            "@MODULES@": "\n".join(module_blocks),
        }
        for token, value in replacements.items():
            template = template.replace(token, value)
        if "@" in template:
            raise CodegenDriverError("manifest template has an unresolved token")
        MANIFEST_PATH.write_text(template, encoding="utf-8", newline="\n")
    except OSError as error:
        raise CodegenDriverError("could not write the local manifest") from error


def _sdk_cli_path() -> Path:
    if os.name == "nt":
        platform = "win-amd64"
        executable = "rexglue.exe"
    elif sys.platform == "linux":
        platform = "linux-amd64"
        executable = "rexglue"
    else:
        raise CodegenDriverError("codegen is supported here only on Windows and Linux x64")
    return SDK_ROOT / "out" / "install" / platform / "bin" / executable


def _verify_sdk_version(cli: Path) -> str:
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
    except (OSError, subprocess.TimeoutExpired) as error:
        raise CodegenDriverError("could not query the installed ReXGlue CLI version") from error

    version = result.stdout.splitlines()[0].strip() if result.stdout else ""
    if result.returncode != 0 or version != EXPECTED_SDK_VERSION:
        raise CodegenDriverError("installed ReXGlue CLI does not match the v0.15.0 pin")
    return version



@lru_cache(maxsize=1)
def _known_vmx128_xops() -> frozenset[int]:
    opcode_table = SDK_ROOT / "thirdparty" / "disasm" / "ppc-dis.c"
    try:
        text = opcode_table.read_text(encoding="utf-8")
    except OSError:
        return frozenset()
    return frozenset(int(value) & 0x7F3 for value in re.findall(r"VX128_1\(4,\s*(\d+)\)", text))


@lru_cache(maxsize=1)
def _known_standard_vx_xops() -> frozenset[int]:
    opcode_table = SDK_ROOT / "thirdparty" / "disasm" / "ppc-dis.c"
    try:
        text = opcode_table.read_text(encoding="utf-8")
    except OSError:
        return frozenset()
    return frozenset(
        int(value) & 0x7FF
        for value in re.findall(
            r'\{\s*"[^"]+"\s*,\s*VX\(4,\s*(\d+)\)\s*,\s*VX_MASK', text
        )
    )


def _warning_category(line: str) -> str:
    lowered = line.lower()
    if "unable to decode instruction" in lowered:
        return "instruction_decode"
    if any(term in lowered for term in ("unresolved", "jump table", "indirect", "branch", "millicode", "pdata")):
        return "analysis"
    if any(term in lowered for term in ("manifest", "configuration", "input path")):
        return "configuration"
    return "other"


def _failure_category(text: str) -> str:
    lowered = text.lower()
    if "out_directory_path" in lowered or "output directory" in lowered:
        return "manifest_output_path"
    if any(term in lowered for term in ("game_root", "game root", "entrypoint xex")):
        return "manifest_input_path"
    if "manifest" in lowered or "toml" in lowered:
        return "manifest"
    if any(term in lowered for term in ("unresolved", "millicode")):
        return "analysis_validation"
    if "validation failed" in lowered:
        return "analysis_validation"
    if "validation" in lowered:
        return "validation"
    if any(term in lowered for term in ("compiler", "linker", "toolchain")):
        return "toolchain"
    if "tool app" in lowered:
        return "runtime_tool"
    return "codegen"


def _record_log_line(summary: dict[str, Any], line: str) -> None:
    line = ANSI_ESCAPE.sub("", line)

    function_match = FUNCTION_COUNT.search(line)
    if function_match:
        count = int(function_match.group(1))
        summary["function_count"] = (summary["function_count"] or 0) + count

    files_match = CODEGEN_SUMMARY.search(line)
    if files_match:
        written, unchanged, deleted, modules = map(int, files_match.groups())
        summary["generated_files"] = {
            "written": written,
            "unchanged": unchanged,
            "deleted": deleted,
            "modules_up_to_date": modules,
        }

    decode_warning = UNDECODABLE_INSTRUCTION.search(line)
    if decode_warning:
        raw_word = int(decode_warning.group(1), 16)
        raw_bytes = raw_word.to_bytes(4, byteorder=sys.byteorder)
        instruction = int.from_bytes(raw_bytes, byteorder="big")
        primary = (instruction >> 26) & 0x3F
        if primary == 4:
            xop = instruction & 0x7F3
            standard_xop = instruction & 0x7FF
            if xop in _known_vmx128_xops():
                family = "vmx128_format1_known"
            elif standard_xop in _known_standard_vx_xops():
                family = "primary4_standard_vx_pattern"
            else:
                family = "primary4_unlisted"
        elif primary in (5, 6):
            family = "primary5_or_6"
        else:
            family = "other_primary"
        families = summary["decode_warning_families"]
        families[family] = families.get(family, 0) + 1

    branch_match = UNRESOLVED_BRANCH_PAIR.search(line)
    if branch_match:
        target, source = branch_match.groups()
        site = {"source": f"0x{source.upper()}", "target": f"0x{target.upper()}"}
        if site not in summary["unresolved_branch_sites"]:
            summary["unresolved_branch_sites"].append(site)

    call_match = UNRESOLVED_FUNCTION_PAIR.search(line)
    if call_match:
        target, source = call_match.groups()
        site = {"source": f"0x{source.upper()}", "target": f"0x{target.upper()}"}
        if site not in summary["unresolved_call_sites"]:
            summary["unresolved_call_sites"].append(site)

    analysis_pair = ANALYSIS_ERROR_PAIR.search(line)
    if analysis_pair:
        target, source, opcode, repeated_target, repeated_source = analysis_pair.groups()
        if target.upper() == repeated_target.upper() and source.upper() == repeated_source.upper():
            site = {"source": f"0x{source.upper()}", "target": f"0x{target.upper()}"}
            key = "unresolved_call_sites" if opcode.lower() == "bl" else "unresolved_branch_sites"
            if site not in summary[key]:
                summary[key].append(site)

    outside_function_match = BRANCH_OUTSIDE_FUNCTION_PAIR.search(line)
    if outside_function_match:
        source, target = outside_function_match.groups()
        site = {"source": f"0x{source.upper()}", "target": f"0x{target.upper()}"}
        if site not in summary["unresolved_branch_sites"]:
            summary["unresolved_branch_sites"].append(site)
            summary["unresolved_branches"] += 1

    if re.search(r"\bunresolved(?: conditional)? branch\b", line, re.IGNORECASE):
        summary["unresolved_branches"] += 1
    if re.search(r"\bunresolved (?:bl target|function)\b", line, re.IGNORECASE):
        summary["unresolved_calls"] += 1

    validation_match = VALIDATION_SUMMARY.search(line)
    if validation_match:
        calls, millicode = map(int, validation_match.groups())
        summary["unresolved_calls"] = max(summary["unresolved_calls"], calls)
        summary["unresolved_branches"] = max(summary["unresolved_branches"], calls)
        summary["millicode_errors"] = max(summary["millicode_errors"], millicode)
        summary["failure_category"] = "analysis_validation"

    category_match = ANALYSIS_CATEGORY_COUNT.search(line)
    if category_match:
        category, count_text = category_match.groups()
        count = int(count_text)
        if category == "UnresolvedCall":
            summary["unresolved_calls"] = max(summary["unresolved_calls"], count)
            summary["unresolved_branches"] = max(summary["unresolved_branches"], count)
        else:
            summary["millicode_errors"] = max(summary["millicode_errors"], count)
        summary["failure_category"] = "analysis_validation"

    total_match = TOTAL_ANALYSIS_ERRORS.search(line)
    if total_match:
        summary["analysis_errors_total"] = max(
            summary["analysis_errors_total"], int(total_match.group(1))
        )
        summary["failure_category"] = "analysis_validation"

    if "validation failed" in line.lower():
        summary["failure_category"] = "analysis_validation"
    elif "manifest" in line.lower() and "error" in line.lower():
        summary["failure_category"] = "manifest"

    failure_match = FAILURE_SUMMARY.search(line)
    if failure_match:
        failure_text = failure_match.group(1).lower()
        summary["failure_category"] = _failure_category(failure_text)
        markers = {
            "manifest": ("manifest", "toml"),
            "game_root": ("game_root", "game root"),
            "entrypoint": ("entrypoint",),
            "output_directory": ("out_directory_path", "output directory"),
            "tool_app": ("tool app",),
            "analysis_validation": ("unresolved", "millicode", "validation"),
            "xex": ("xex",),
        }
        summary["failure_markers"] = [
            marker
            for marker, terms in markers.items()
            if any(term in failure_text for term in terms)
        ]

    if (
        re.search(r"\[\s*w\s*\]|\bwarn(?:ing)?\b", line, re.IGNORECASE)
        or "unable to decode instruction" in line.lower()
    ):
        category = _warning_category(line)
        categories = summary["warnings_by_category"]
        categories[category] = categories.get(category, 0) + 1


def _write_summary(summary: dict[str, Any]) -> None:
    try:
        SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = SUMMARY_PATH.with_suffix(".json.tmp")
        temporary_path.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(SUMMARY_PATH)
    except OSError as error:
        raise CodegenDriverError("could not write the scrubbed report under build/reports") from error


def _run_codegen(cli: Path, summary: dict[str, Any]) -> int:
    command = [str(cli), "--log-level", "trace", "codegen", str(MANIFEST_PATH), "--ignore-stamp"]
    try:
        process = subprocess.Popen(
            command,
            cwd=PROJECT_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as error:
        raise CodegenDriverError("could not start the pinned ReXGlue CLI") from error

    if process.stdout is not None:
        for line in process.stdout:
            _record_log_line(summary, line)
    return process.wait()








def _print_summary(summary: dict[str, Any]) -> None:
    print(
        "Codegen "
        f"{summary['status']}: SDK={summary['sdk_version']}, "
        f"functions={summary['function_count']}, "
        f"unresolved_branches={summary['unresolved_branches']}, "
        f"unresolved_branch_sites={len(summary['unresolved_branch_sites'])}, "
        f"unresolved_calls={summary['unresolved_calls']}, "
        f"analysis_errors_total={summary['analysis_errors_total']}, "
        f"warnings={summary['warnings_by_category']}, "
        f"decode_families={summary['decode_warning_families']}"
    )
    print(
        "unresolved_call_sites="
        + ",".join(
            f"{site['source']}->{site['target']}" for site in summary["unresolved_call_sites"]
        )
    )
    if summary["failure_category"] is not None:
        print(f"Failure category: {summary['failure_category']}")
    print("Scrubbed report: build/reports/codegen-summary.json")


def main() -> int:
    summary = _new_summary()
    game_dir = os.environ.get("ORC_GAME_DIR")
    if not game_dir:
        summary["failure_category"] = "missing_game_directory_environment"
        summary["status"] = "failed"
        _write_summary(summary)
        print("Codegen failed: ORC_GAME_DIR is unset.", file=sys.stderr)
        return 2

    try:
        game_root = Path(game_dir).expanduser().resolve(strict=True)
        metadata = collect_manifest(game_root)
        summary.update(
            {
                "default_xex_sha256": metadata["default_xex_sha256"],
                "file_count": metadata["file_count"],
                "total_size_bytes": metadata["total_size_bytes"],
            }
        )
        known_builds = load_known_builds()
        match = find_known_build_match(metadata, known_builds)
        if match is None:
            summary["failure_category"] = "known_build_mismatch"
            raise CodegenDriverError("game-folder metadata did not match known_builds.toml")
        summary["known_build_record"] = match
        _verify_sdk_patch()
        _write_manifest(game_root)
        cli = _sdk_cli_path()
        if not cli.is_file():
            raise CodegenDriverError("the pinned ReXGlue CLI is not installed for this platform")
        summary["sdk_version"] = _verify_sdk_version(cli)
        summary["status"] = "running"
        _write_summary(summary)

        summary["exit_code"] = _run_codegen(cli, summary)
        summary["status"] = "succeeded" if summary["exit_code"] == 0 else "failed"
        if summary["exit_code"] == 0 and (
            summary["unresolved_branches"]
            or summary["unresolved_calls"]
            or summary["analysis_errors_total"]
            or summary["millicode_errors"]
        ):
            summary["exit_code"] = 1
            summary["status"] = "failed"
            summary["failure_category"] = "analysis_validation"
        elif summary["exit_code"] != 0 and summary["failure_category"] is None:
            summary["failure_category"] = "codegen"
    except (ValidationError, CodegenDriverError, OSError, subprocess.SubprocessError) as error:
        summary["status"] = "failed"
        summary["failure_category"] = summary["failure_category"] or "preflight"
        _write_summary(summary)
        print(f"Codegen failed: {error}", file=sys.stderr)
        return 1

    _write_summary(summary)
    _print_summary(summary)
    return int(summary["exit_code"] or 0)


if __name__ == "__main__":
    raise SystemExit(main())
