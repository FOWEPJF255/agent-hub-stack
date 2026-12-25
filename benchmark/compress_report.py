#!/usr/bin/env python3
"""Offline context-compression and heuristic token-estimate report CLI.

Standard library only; makes no network or LLM API calls.
Token counts are heuristic estimates (ASCII ~4 chars/token, non-ASCII ~1.5 chars/token),
not billed tokenizer outputs.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parent
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from run_benchmark import stack_preprocess  # noqa: E402


def estimate_tokens(text: str) -> int:
    """Return a deterministic heuristic token estimate for mixed ASCII/CJK text."""
    if not text:
        return 0
    ascii_chars = sum(1 for ch in text if ord(ch) < 128)
    non_ascii_chars = len(text) - ascii_chars
    return math.ceil(ascii_chars / 4.0 + non_ascii_chars / 1.5)


def _reduction_pct(raw_value: int, compressed_value: int) -> float:
    if raw_value <= 0:
        return 0.0
    return round((1.0 - compressed_value / raw_value) * 100.0, 2)


def _truth_path(fixture_path: Path) -> Path:
    return fixture_path.with_suffix(".ground_truth.json")


def build_report(
    scenarios_path: Path = BENCH_DIR / "scenarios.json",
    fixtures_dir: Path = BENCH_DIR / "fixtures",
) -> dict:
    """Run stack_preprocess across configured fixtures and compute compression metrics."""
    payload = json.loads(scenarios_path.read_text(encoding="utf-8"))
    scenarios = payload.get("scenarios") or []

    rows: list[dict] = []
    total_raw_bytes = 0
    total_summary_bytes = 0
    total_raw_tokens = 0
    total_summary_tokens = 0
    all_ok = True

    for scenario in scenarios:
        fixture_path = fixtures_dir / scenario["fixture"]
        raw = fixture_path.read_text(encoding="utf-8", errors="replace")
        summary, raw_bytes, summary_bytes = stack_preprocess(fixture_path.name, raw)

        raw_tokens = estimate_tokens(raw)
        summary_tokens = estimate_tokens(summary)

        truth_file = _truth_path(fixture_path)
        checks = scenario.get("quality_checks") or []
        accuracy_ok = True
        mismatches: dict[str, dict] = {}
        if truth_file.is_file() and checks:
            expected = json.loads(truth_file.read_text(encoding="utf-8"))
            actual = json.loads(summary)
            for key in checks:
                if actual.get(key) != expected.get(key):
                    accuracy_ok = False
                    mismatches[key] = {
                        "expected": expected.get(key),
                        "actual": actual.get(key),
                    }
        if not accuracy_ok:
            all_ok = False

        total_raw_bytes += raw_bytes
        total_summary_bytes += summary_bytes
        total_raw_tokens += raw_tokens
        total_summary_tokens += summary_tokens

        rows.append(
            {
                "id": scenario["id"],
                "fixture": scenario["fixture"],
                "raw_bytes": raw_bytes,
                "summary_bytes": summary_bytes,
                "byte_reduction_pct": _reduction_pct(raw_bytes, summary_bytes),
                "estimated_raw_tokens": raw_tokens,
                "estimated_summary_tokens": summary_tokens,
                "token_reduction_pct": _reduction_pct(raw_tokens, summary_tokens),
                "accuracy_ok": accuracy_ok,
                "mismatches": mismatches,
            }
        )

    return {
        "token_estimator": "heuristic (ascii/4 + non_ascii/1.5, ceil)",
        "scenarios_count": len(rows),
        "all_accuracy_ok": all_ok,
        "totals": {
            "raw_bytes": total_raw_bytes,
            "summary_bytes": total_summary_bytes,
            "byte_reduction_pct": _reduction_pct(total_raw_bytes, total_summary_bytes),
            "estimated_raw_tokens": total_raw_tokens,
            "estimated_summary_tokens": total_summary_tokens,
            "token_reduction_pct": _reduction_pct(total_raw_tokens, total_summary_tokens),
        },
        "scenarios": rows,
    }


def render_markdown(report: dict) -> str:
    """Format the compression report as a concise Markdown table."""
    lines = [
        "# Offline Context Compression Report",
        "",
        f"Token estimator: `{report['token_estimator']}` (offline estimate, not billed tokenizer output).",
        "",
        "| Scenario | Raw Bytes | Summary Bytes | Byte Saved | Est. Raw Tokens | Est. Summary Tokens | Token Saved | Ground Truth |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in report["scenarios"]:
        status = "PASS" if row["accuracy_ok"] else "FAIL"
        lines.append(
            f"| `{row['id']}` | {row['raw_bytes']} | {row['summary_bytes']} | "
            f"{row['byte_reduction_pct']:.2f}% | {row['estimated_raw_tokens']} | "
            f"{row['estimated_summary_tokens']} | {row['token_reduction_pct']:.2f}% | {status} |"
        )
    totals = report["totals"]
    overall = "PASS" if report["all_accuracy_ok"] else "FAIL"
    lines.append(
        f"| **Total** | **{totals['raw_bytes']}** | **{totals['summary_bytes']}** | "
        f"**{totals['byte_reduction_pct']:.2f}%** | **{totals['estimated_raw_tokens']}** | "
        f"**{totals['estimated_summary_tokens']}** | **{totals['token_reduction_pct']:.2f}%** | **{overall}** |"
    )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate an offline context-compression and heuristic token-estimate report."
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format (default: markdown).",
    )
    parser.add_argument(
        "--scenarios",
        type=Path,
        default=BENCH_DIR / "scenarios.json",
        help="Path to scenarios.json.",
    )
    parser.add_argument(
        "--fixtures",
        type=Path,
        default=BENCH_DIR / "fixtures",
        help="Path to fixtures directory.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output file path (prints to stdout when omitted).",
    )
    args = parser.parse_args(argv)

    report = build_report(scenarios_path=args.scenarios, fixtures_dir=args.fixtures)
    rendered = (
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.format == "json"
        else render_markdown(report)
    )
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0 if report["all_accuracy_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
