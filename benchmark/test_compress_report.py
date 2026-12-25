import json
import tempfile
import unittest
from pathlib import Path

from compress_report import build_report, estimate_tokens, main, render_markdown


class CompressReportTests(unittest.TestCase):
    def test_estimate_tokens_handles_empty_ascii_and_cjk(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens("abcd"), 1)
        self.assertEqual(estimate_tokens("abcde"), 2)
        self.assertEqual(estimate_tokens("你好世界"), 3)
        self.assertGreater(estimate_tokens("hello 你好"), estimate_tokens("hello "))

    def test_build_report_matches_public_fixtures_and_computes_savings(self):
        report = build_report()
        self.assertTrue(report["all_accuracy_ok"])
        self.assertGreaterEqual(report["scenarios_count"], 3)
        totals = report["totals"]
        self.assertGreater(totals["raw_bytes"], totals["summary_bytes"])
        self.assertGreater(totals["byte_reduction_pct"], 90.0)
        self.assertGreater(totals["token_reduction_pct"], 90.0)
        for row in report["scenarios"]:
            self.assertTrue(row["accuracy_ok"], row["id"])
            self.assertGreater(row["raw_bytes"], row["summary_bytes"])

    def test_render_markdown_contains_table_and_total_row(self):
        report = build_report()
        md = render_markdown(report)
        self.assertIn("# Offline Context Compression Report", md)
        self.assertIn("| Scenario |", md)
        self.assertIn("| **Total** |", md)
        self.assertIn("PASS", md)

    def test_cli_returns_nonzero_on_ground_truth_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixtures = tmp_path / "fixtures"
            fixtures.mkdir()
            (fixtures / "file_tree.txt").write_text("a.py\nb.txt\n", encoding="utf-8")
            (fixtures / "file_tree.ground_truth.json").write_text(
                json.dumps({"py_files": 999}), encoding="utf-8"
            )
            scenarios = tmp_path / "scenarios.json"
            scenarios.write_text(
                json.dumps(
                    {
                        "scenarios": [
                            {
                                "id": "mismatch_case",
                                "fixture": "file_tree.txt",
                                "quality_checks": ["py_files"],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            out_file = tmp_path / "report.json"
            exit_code = main(
                [
                    "--format",
                    "json",
                    "--scenarios",
                    str(scenarios),
                    "--fixtures",
                    str(fixtures),
                    "--output",
                    str(out_file),
                ]
            )
            self.assertEqual(exit_code, 1)
            data = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertFalse(data["all_accuracy_ok"])
            self.assertEqual(
                data["scenarios"][0]["mismatches"]["py_files"],
                {"expected": 999, "actual": 1},
            )
