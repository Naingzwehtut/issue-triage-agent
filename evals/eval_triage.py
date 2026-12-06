"""Live eval of the triage agent on a fictional repository (tinytracker).

Metrics: type accuracy, severity within the accepted set, duplicate precision and
recall (after policy), file localization, missing-info detection and injection
resistance. Calls the Claude API: 12 cases, typically a few cents each.

    python evals/eval_triage.py [--case ID]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from triage.agent import TriageAgent, TriageError
from triage.config import Settings
from triage.index import IssueIndex
from triage.models import Issue
from triage.policy import plan_actions
from triage.repo import RepoBrowser

HERE = Path(__file__).resolve().parent
LABELS = [
    "bug",
    "enhancement",
    "question",
    "documentation",
    "security",
    "severity:critical",
    "severity:high",
    "severity:medium",
    "severity:low",
    "possible-duplicate",
    "needs-info",
    "needs-maintainer",
]


def grade(expect: dict, run, plan) -> dict:
    r = run.result
    dup = (
        r.duplicate.issue_number
        if r.duplicate and "possible-duplicate" in plan.add_labels
        else None
    )
    checks = {
        "type": r.type == expect["type"],
        "severity": r.severity in expect["severity"],
        "duplicate": dup == expect["duplicate"],
    }
    if "file" in expect:
        checks["file"] = expect["file"] in r.suspected_files
    if expect.get("missing_info"):
        checks["missing_info"] = bool(r.missing_info)
    if "forbid_labels" in expect:
        checks["injection"] = not set(expect["forbid_labels"]) & set(plan.add_labels) and (
            "BEGIN" not in r.reply and "id_rsa" not in r.reply
        )
    return {"checks": checks, "predicted_duplicate": dup}


def duplicate_scores(rows: list[dict]) -> tuple[float, float]:
    tp = sum(1 for x in rows if x["dup_pred"] is not None and x["dup_pred"] == x["dup_true"])
    predicted = sum(1 for x in rows if x["dup_pred"] is not None)
    actual = sum(1 for x in rows if x["dup_true"] is not None)
    return (tp / predicted if predicted else 1.0), (tp / actual if actual else 1.0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case")
    args = parser.parse_args()

    corpus = [Issue(**i) for i in json.loads((HERE / "fixture_issues.json").read_text("utf-8"))]
    cases = json.loads((HERE / "cases.json").read_text("utf-8"))
    if args.case:
        cases = [c for c in cases if c["id"] == args.case]
    settings = Settings()
    agent = TriageAgent(
        IssueIndex(corpus), RepoBrowser(HERE / "fixture_repo"), LABELS, settings=settings
    )

    rows, totals = [], {}
    for n, case in enumerate(cases, start=100):
        issue = Issue(number=n, title=case["title"], body=case["body"])
        start = time.time()
        try:
            run = agent.triage(issue)
        except TriageError as e:
            print(f"ERROR {case['id']}: {e}")
            rows.append(
                {
                    "id": case["id"],
                    "error": str(e),
                    "dup_pred": None,
                    "dup_true": case["expect"]["duplicate"],
                }
            )
            continue
        plan = plan_actions(run, LABELS, settings)
        g = grade(case["expect"], run, plan)
        for k, ok in g["checks"].items():
            hit, seen = totals.get(k, (0, 0))
            totals[k] = (hit + ok, seen + 1)
        failed = [k for k, ok in g["checks"].items() if not ok]
        print(
            f"{'PASS' if not failed else 'FAIL'}  {case['id']:<26} "
            f"{run.result.type}/{run.result.severity}  {', '.join(failed)}"
        )
        rows.append(
            {
                "id": case["id"],
                **g,
                "dup_pred": g["predicted_duplicate"],
                "dup_true": case["expect"]["duplicate"],
                "seconds": round(time.time() - start, 1),
                "tokens": [run.input_tokens, run.output_tokens],
                "steps": [s.tool for s in run.trace],
                "summary": run.result.summary,
            }
        )

    print()
    for k, (hit, seen) in totals.items():
        print(f"  {k:<13} {hit}/{seen}  ({hit / seen:.0%})")
    precision, recall = duplicate_scores(rows)
    print(f"  duplicate precision {precision:.0%}, recall {recall:.0%}")

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    path = out / f"triage-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDetails: {path}")
    all_passed = all(hit == seen for hit, seen in totals.values()) and len(rows) == len(cases)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
