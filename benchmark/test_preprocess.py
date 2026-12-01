import json
import unittest

from run_benchmark import BENCH, FIX, stack_preprocess


class PreprocessTests(unittest.TestCase):
    def test_public_fixtures_match_ground_truth(self):
        scenarios = json.loads((BENCH / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
        self.assertTrue(scenarios)
        for scenario in scenarios:
            with self.subTest(scenario=scenario["id"]):
                fixture = FIX / scenario["fixture"]
                raw = fixture.read_text(encoding="utf-8")
                truth_file = fixture.with_suffix(".ground_truth.json")
                expected = json.loads(truth_file.read_text(encoding="utf-8"))
                summary, _, _ = stack_preprocess(fixture.name, raw)
                actual = json.loads(summary)
                for field in scenario["quality_checks"]:
                    self.assertEqual(actual[field], expected[field], field)

    def test_access_log_ignores_non_object_and_invalid_lines(self):
        raw = "\n".join([
            '{"level":"ERROR"}',
            "null",
            "[]",
            "0",
            '"text"',
            "false",
            "{invalid",
            "",
            '{"level":"FATAL"}',
            '{"level":"WARN"}',
        ])
        summary, _, _ = stack_preprocess("access_log_example.jsonl", raw)
        self.assertEqual(json.loads(summary), {"error_count": 2, "lines": 10})

    def test_git_summary_uses_utf8_byte_counts(self):
        raw = "commit abc\nAuthor: Zo\u00eb <author@example.com>\n"
        summary, raw_bytes, summary_bytes = stack_preprocess("git_log_example.txt", raw)
        self.assertEqual(json.loads(summary), {
            "commit_count": 1,
            "top_author": "Zo\u00eb",
            "unique_authors": 1,
        })
        self.assertEqual(raw_bytes, len(raw.encode("utf-8")))
        self.assertEqual(summary_bytes, len(summary.encode("utf-8")))
        self.assertGreater(raw_bytes, len(raw))
        self.assertGreater(summary_bytes, len(summary))

    def test_file_tree_ignores_blanks_and_non_py_extensions(self):
        raw = "\n".join([
            "src/app.py",
            "  src/helper.py  ",
            "",
            "   ",
            "src/app.pyc",
            "src/types.pyi",
            "README.md",
        ])
        summary, _, _ = stack_preprocess("file_tree.txt", raw)
        self.assertEqual(json.loads(summary), {"py_files": 2, "total_lines": 7})

    def test_crlf_and_utf8_bom_inputs_preserve_raw_byte_counts(self):
        git_raw = "\ufeffcommit abc\r\nAuthor: Alice <a@example.com>\r\n"
        git_summary, git_bytes, _ = stack_preprocess("git_log.txt", git_raw)
        self.assertEqual(
            json.loads(git_summary),
            {"commit_count": 1, "top_author": "Alice", "unique_authors": 1},
        )
        self.assertEqual(git_bytes, len(git_raw.encode("utf-8")))

        log_raw = '\ufeff{"level":"ERROR"}\r\n{"level":"INFO"}\r\n'
        log_summary, log_bytes, _ = stack_preprocess("access_log.jsonl", log_raw)
        self.assertEqual(json.loads(log_summary), {"error_count": 1, "lines": 2})
        self.assertEqual(log_bytes, len(log_raw.encode("utf-8")))

        tree_raw = "\ufeffa.py\r\nb.txt\r\n"
        tree_summary, tree_bytes, _ = stack_preprocess("file_tree.txt", tree_raw)
        self.assertEqual(json.loads(tree_summary), {"py_files": 1, "total_lines": 2})
        self.assertEqual(tree_bytes, len(tree_raw.encode("utf-8")))

    def test_basename_routing_and_unknown_fixture_truncation(self):
        nested_summary, _, _ = stack_preprocess(
            "fixtures/git_log_cases/file_tree.txt",
            "a.py\nb.py\n",
        )
        self.assertEqual(json.loads(nested_summary), {"py_files": 2, "total_lines": 2})

        short_raw = "\ufeffhello"
        short_summary, short_bytes, _ = stack_preprocess("notes.md", short_raw)
        self.assertEqual(short_summary, "hello")
        self.assertEqual(short_bytes, len(short_raw.encode("utf-8")))

        long_summary, _, _ = stack_preprocess("notes.md", "x" * 2005)
        self.assertEqual(len(long_summary), 2003)
        self.assertTrue(long_summary.endswith("..."))
