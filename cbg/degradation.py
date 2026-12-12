#!/usr/bin/env python3
"""Chapter 12's measurement: what each degradation strategy costs.

The five constraints are cheap to write. The expensive decision is what happens
*after* one fires, and the four candidate answers are not variants of one idea:

  accept          admit it as if nothing happened  -> the violation becomes audit
                                                      data nobody reads
  mark_uncertain  admit it flagged                 -> recall kept, but every
                                                      consumer must honour the flag
  drop            remove it silently               -> the row stops existing and
                                                      nobody is told
  refuse          reject it, keep the refusal      -> the query surface stays
                                                      clean, and the refusal is
                                                      itself a record

Same violation, four different products. This script prices them on both datasets
the book uses: the 400 real records (where every violation is a *warning*) and the
40 injected faults (24 of which are *errors*). The two must be reported apart -
chapter 16 spends a chapter on why.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from . import extract, schema
from .experiments import build_faults
from .validate import Policy, decide

ROOT = Path(__file__).resolve().parent.parent
STRATEGIES = ("accept", "mark_uncertain", "drop", "refuse")


def apply_policy(records: list[dict], policy: Policy) -> dict:
    states: Counter = Counter()
    by_kind: Counter = Counter()
    for rec in records:
        violations = schema.check(rec)
        d = decide(rec, violations, policy)
        states[d.state] += 1
        for v in violations:
            by_kind[v.kind] += 1
    return {
        "policy": policy.as_dict(),
        "records": len(records),
        "admitted": states["admitted"],
        "admitted_uncertain": states["admitted_uncertain"],
        "refused": states["refused"],
        "dropped": states["dropped"],
        # "Silent" is the only number that matters for a decision: the row is in
        # the store (or gone) and no flag marks it as disputed.
        "silent": states["admitted"] + states["dropped"],
        "violations_by_kind": dict(sorted(by_kind.items())),
    }


def matrix(real: list[dict], faults: list[dict]) -> dict:
    rows = []
    for on_error in STRATEGIES:
        for on_warn in STRATEGIES:
            policy = Policy(on_error=on_error, on_warn=on_warn)
            rows.append(
                {
                    "on_error": on_error,
                    "on_warn": on_warn,
                    "faults": apply_policy([f["record"] for f in faults], policy),
                    "real": apply_policy(real, policy),
                }
            )
    return {"grid": rows}


def summary(result: dict) -> list[str]:
    """The four combinations worth putting in the book, not all sixteen.

    Sixteen rows hide the point: what changes the product is whether the *error*
    path refuses, drops, flags or accepts, and separately what the *warning* path
    does to the 172 real rows.
    """
    lines = []
    by = {(r["on_error"], r["on_warn"]): r for r in result["grid"]}

    lines.append("## Errors: 24 injected faults, warning path fixed at `mark_uncertain`")
    lines.append("")
    lines.append("| error strategy | refused | dropped | flagged | accepted silently |")
    lines.append("|---|---|---|---|---|")
    for s in STRATEGIES:
        r = by[(s, "mark_uncertain")]["faults"]
        silent = r["admitted"]
        lines.append(
            f"| `{s}` | {r['refused']} | {r['dropped']} | {r['admitted_uncertain']} | {silent} |"
        )

    lines.append("")
    lines.append("## Warnings: 172 real rows, error path fixed at `refuse`")
    lines.append("")
    lines.append("| warning strategy | admitted clean | admitted flagged | refused | dropped |")
    lines.append("|---|---|---|---|---|")
    for s in STRATEGIES:
        r = by[("refuse", s)]["real"]
        lines.append(
            f"| `{s}` | {r['admitted']} | {r['admitted_uncertain']} | {r['refused']} | {r['dropped']} |"
        )
    lines.append("")
    lines.append("`accept` on warnings puts all 400 rows in the store with nothing marking")
    lines.append("the 172 disputed ones; `drop` removes the same 172 and leaves no trace.")
    return lines


def run(out: Path) -> dict:
    records = extract.load_lease()
    faults = build_faults(records)
    result = matrix(records, faults)
    result["inputs"] = {
        "records": len(records),
        "faults": len(faults),
        "faults_error_severity": sum(
            1 for f in faults if any(v.severity == "error" for v in schema.check(f["record"]))
        ),
        "real_violations": sum(len(schema.check(r)) for r in records),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    header = [
        "# Chapter 12 · 四种降级策略的代价",
        "",
        f"真实记录 {result['inputs']['records']} 条，违约 {result['inputs']['real_violations']} 条（全部是 warn）；"
        f"注入故障 {result['inputs']['faults']} 条，其中 {result['inputs']['faults_error_severity']} 条是 error 级。",
        "",
    ]
    (out / "report.md").write_text("\n".join(header + summary(result)) + "\n", encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "12-degradation")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    r = run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
