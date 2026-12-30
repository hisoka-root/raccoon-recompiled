from __future__ import annotations

import sys
import unittest

from tools.codegen import _new_summary, _record_log_line


class CodegenSummaryTests(unittest.TestCase):
    def test_extracts_only_function_and_file_counts(self) -> None:
        summary = _new_summary()
        _record_log_line(summary, "Analyze: 42 total functions after vtable scan")
        _record_log_line(summary, "Codegen summary: 5 written, 2 unchanged, 0 deleted, 1 module(s) up to date")

        self.assertEqual(summary["function_count"], 42)
        self.assertEqual(
            summary["generated_files"],
            {"written": 5, "unchanged": 2, "deleted": 0, "modules_up_to_date": 1},
        )
        self.assertNotIn("log", summary)

    def test_categorizes_warnings_without_retaining_log_text(self) -> None:
        summary = _new_summary()
        _record_log_line(summary, "warning: unresolved conditional branch")

        self.assertEqual(summary["unresolved_branches"], 1)
        self.assertEqual(summary["warnings_by_category"], {"analysis": 1})
        self.assertNotIn("unresolved conditional branch", str(summary))

    def test_categorizes_sdk_warning_without_retaining_instruction_text(self) -> None:
        summary = _new_summary()
        _record_log_line(summary, "[W] Unable to decode instruction")

        self.assertEqual(summary["warnings_by_category"], {"instruction_decode": 1})
        self.assertNotIn("Unable to decode instruction", str(summary))

    def test_counts_undecodable_instruction_warnings_without_text(self) -> None:
        summary = _new_summary()
        _record_log_line(summary, "Unable to decode instruction CB610B10 at 82000000")

        self.assertEqual(summary["warnings_by_category"], {"instruction_decode": 1})
        self.assertEqual(sum(summary["decode_warning_families"].values()), 1)
        self.assertTrue(
            any(name.startswith("vmx128_format1_") for name in summary["decode_warning_families"])
        )
        self.assertNotIn("CB610B10", str(summary))
        self.assertNotIn("82000000", str(summary))

    def test_distinguishes_standard_vx_pattern_from_vmx128_format1(self) -> None:
        summary = _new_summary()
        instruction = 0x10611000
        raw_word = int.from_bytes(instruction.to_bytes(4, "big"), sys.byteorder)
        _record_log_line(summary, f"Unable to decode instruction {raw_word:08X} at 82000000")

        self.assertEqual(
            summary["decode_warning_families"], {"primary4_standard_vx_pattern": 1}
        )

    def test_records_numeric_sites_from_validation_errors(self) -> None:
        summary = _new_summary()
        _record_log_line(
            summary,
            "0x82B99A84 from 0x82B99A80: bl 0x82B99A84 from 0x82B99A80 has a target in no function",
        )
        _record_log_line(
            summary,
            "0x82B99A90 from 0x82B99A88: b 0x82B99A90 from 0x82B99A88 has a target in no function",
        )

        self.assertEqual(
            summary["unresolved_call_sites"],
            [{"source": "0x82B99A80", "target": "0x82B99A84"}],
        )
        self.assertEqual(
            summary["unresolved_branch_sites"],
            [{"source": "0x82B99A88", "target": "0x82B99A90"}],
        )
        self.assertNotIn("has a target in no function", str(summary))

    def test_records_validation_counts_only(self) -> None:
        summary = _new_summary()
        _record_log_line(summary, "UnresolvedCall (3):")
        _record_log_line(summary, "Millicode (1):")
        _record_log_line(summary, "Total: 4 errors")
        _record_log_line(summary, "Failed: Validation failed")

        self.assertEqual(summary["unresolved_calls"], 3)
        self.assertEqual(summary["unresolved_branches"], 3)
        self.assertEqual(summary["millicode_errors"], 1)
        self.assertEqual(summary["analysis_errors_total"], 4)
        self.assertEqual(summary["failure_category"], "analysis_validation")

    def test_categorizes_sdk_failure_without_retaining_its_text(self) -> None:
        summary = _new_summary()
        _record_log_line(summary, "Failed: Failed to load manifest")

        self.assertEqual(summary["failure_category"], "manifest")
        self.assertNotIn("Failed to load manifest", str(summary))


if __name__ == "__main__":
    unittest.main()
