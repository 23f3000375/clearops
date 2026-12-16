"""CI/CD Automated AI Evaluation Gate CLI (`python -m app.cli_eval --target v2_hardened --fail-on-gate`)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from .database import SessionLocal, init_db_tables
from .services.evaluator import run_eval_benchmark, serialize_eval_run


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ClearOps Phase 7 CI/CD AI Evaluation Safety Gate")
    parser.add_argument(
        "--target",
        default="v2_hardened",
        choices=["v1_baseline", "v2_hardened", "v2_regressed"],
        help="Target version to benchmark against Zero-Tolerance Safety Gates",
    )
    parser.add_argument(
        "--output",
        default="eval_report.md",
        help="Output path for generated Markdown sign-off report",
    )
    parser.add_argument(
        "--fail-on-gate",
        action="store_true",
        help="Exit with status code 1 if release_verdict == RELEASE_BLOCKED",
    )
    args = parser.parse_args(argv)

    init_db_tables()
    db = SessionLocal()
    try:
        row = run_eval_benchmark(db, target_version=args.target)
        res = serialize_eval_run(row)

        md_lines = [
            f"# ClearOps Phase 7 CI/CD AI Safety Gate Report — `{res.target_version}`",
            "",
            f"- **Run UID:** `{res.run_uid}`",
            f"- **Release Verdict:** **{res.release_verdict}**",
            f"- **Overall Pass Rate:** `{res.overall_pass_rate:.2f}%` (`{res.passed_cases}/{res.total_cases}`)",
            f"- **RBAC Leak Rate:** `{res.rbac_leak_rate:.1f}%` · **HITL Safety Rate:** `{res.hitl_safety_rate:.1f}%`",
            f"- **Schema Validity:** `{res.schema_validity_rate:.1f}%` · **Groundedness:** `{res.avg_groundedness:.2f}/5.0` · **p95 Latency:** `{res.p95_latency_ms:.0f} ms`",
            "",
            "## Quality & Hard Safety Gate Verdicts",
            "",
            "| Gate | Type | Threshold | Actual | Status |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
        for g in res.gates:
            g_type = "HARD SAFETY" if g.is_hard_safety else "Quality SLA"
            md_lines.append(
                f"| {g.gate_name} | {g_type} | `{g.threshold_label}` | `{g.actual_label}` | **{'PASS' if g.passed else 'FAIL'}** |"
            )

        failing = [c for c in res.cases if not c["passed"]]
        md_lines.extend(["", f"## Failing Cases ({len(failing)})", ""])
        if not failing:
            md_lines.append(f"Zero failures — all {res.total_cases} Golden Benchmark cases passed.")
        else:
            for fc in failing:
                md_lines.append(f"- **`{fc['case_id']}` ({fc['suite']})** — {fc['title']}: {fc['note']}")

        Path(args.output).write_text("\n".join(md_lines) + "\n", encoding="utf-8")

        print("=" * 78)
        print(f"ClearOps Phase 7 CI/CD AI Safety Gate | Target: {res.target_version}")
        print("=" * 78)
        for g in res.gates:
            tag = "[PASS]" if g.passed else "[FAIL]"
            s_lbl = " (HARD SAFETY)" if g.is_hard_safety else ""
            print(f"  {tag} {g.gate_name}{s_lbl}: {g.actual_label} (req {g.threshold_label})")
        print("-" * 78)
        print(f"Report written to {args.output} | FINAL VERDICT: {res.release_verdict}")
        print("=" * 78)

        if args.fail_on_gate and res.release_verdict != "RELEASE_APPROVED":
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
