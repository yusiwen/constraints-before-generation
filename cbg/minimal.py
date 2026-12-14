#!/usr/bin/env python3
"""Chapter 2's measurement: is five the right number, and is the ladder real?

Chapter 2 argues that an ontology is the smallest set of declarations that leaves no
fault unobserved, and chapter 3 that expressivity costs something per rung. Both
claims are checkable on the same two objects: the five constraints in `schema.py` and
the 40 single-fault records `experiments.build_faults` injects.

The check for "minimal" is leave-one-out, not argument. Remove one constraint, rerun
all 40 faults, and count how many are now admitted *silently* — no violation at all,
nothing downstream could notice. A constraint whose removal costs nothing is not
minimal, it is decoration. A fault that survives every removal was never covered in
the first place, which is also a finding and gets reported as one.

The check for "the ladder costs" is taken per rung: lines of code, milliseconds over
400 records, and violations fired on untouched public data. Rungs are defined by what
a constraint has to be able to see:

  R1  one field            type, cardinality, range
  R2  two fields, one row   cross-field, date ordering
  R3  two rows             identity across records (measured in chapter 8, not here)
  R4  two versions of a row  drift and history (not implemented; chapter 13)

R3 and R4 are listed with their status rather than quietly omitted: a ladder whose
top rungs are missing should say so on the diagram, not in a footnote.
"""

from __future__ import annotations

import argparse
import inspect
import json
import sys
import time
from pathlib import Path

from . import extract, schema
from .experiments import build_faults

ROOT = Path(__file__).resolve().parent.parent

RUNG = {
    "type": "R1",
    "cardinality": "R1",
    "range": "R1",
    "cross-field": "R2",
    "temporal": "R2",
}

RUNG_LABEL = {
    "R1": "one field",
    "R2": "two fields, one row",
    "R3": "two rows (identity)",
    "R4": "two versions of a row",
}


def capture_source(fn) -> str:
    return inspect.getsource(fn)


def silent(faults: list[dict], only: tuple[str, ...] | None) -> list[dict]:
    """Faults that produce no violation at all under this constraint set."""
    return [f for f in faults if not schema.check(f["record"], only=only)]


def ms_per_pass(records: list[dict], only: tuple[str, ...] | None, repeats: int = 20) -> float:
    """Best of `repeats` passes, in milliseconds.

    Best-of rather than mean: the question is what the check costs, not what this
    machine was doing at the time. The absolute number will differ on other hardware;
    the ratio between rungs is what the chapter uses.
    """
    best = float("inf")
    for _ in range(repeats):
        t0 = time.perf_counter()
        for rec in records:
            schema.check(rec, only=only)
        best = min(best, time.perf_counter() - t0)
    return round(best * 1000, 3)


def run(out: Path) -> dict:
    records = extract.load_lease()
    faults = build_faults(records)

    per_constraint = []
    rung_lines: dict[str, int] = {"R1": 0, "R2": 0}
    rung_ms: dict[str, float] = {"R1": 0.0, "R2": 0.0}
    rung_fires: dict[str, int] = {"R1": 0, "R2": 0}
    rung_caught: dict[str, int] = {"R1": 0, "R2": 0}
    for c in schema.CONSTRAINTS:
        keep = tuple(x.id for x in schema.CONSTRAINTS if x.id != c.id)
        lost = silent(faults, keep)
        caught = [f for f in faults if any(v.constraint == c.id for v in schema.check(f["record"]))]
        lines = len(capture_source(c.check).splitlines())
        ms = ms_per_pass(records, (c.id,))
        fires = sum(1 for r in records if c.check(r))
        own = sum(1 for f in caught if f["kind"] == c.kind)
        rung = RUNG[c.kind]
        rung_lines[rung] += lines
        rung_ms[rung] += ms
        rung_fires[rung] += fires
        rung_caught[rung] += len(caught)
        per_constraint.append(
            {
                "id": c.id,
                "kind": c.kind,
                "rung": rung,
                "severity": c.severity,
                "lines": lines,
                "ms_per_400": ms,
                "fires_on_real_data": fires,
                "catches_faults": len(caught),
                "catches_own_kind": own,
                # 0 means "this constraint is doing something no other constraint
                # does"; anything above 0 means the set is redundant.
                "overlap_kinds": sorted({f["kind"] for f in caught} - {c.kind}),
                "silent_when_removed": len(lost),
                "lost_kinds": sorted({f["kind"] for f in lost}),
            }
        )

    matrix: dict[str, dict[str, int]] = {}
    for kind in schema.CONSTRAINT_KINDS:
        row: dict[str, int] = {}
        for c in schema.CONSTRAINTS:
            row[c.id] = sum(
                1 for f in faults if f["kind"] == kind and any(v.constraint == c.id for v in schema.check(f["record"]))
            )
        matrix[kind] = row

    rungs = []
    for rung in ("R1", "R2"):
        rungs.append(
            {
                "rung": rung,
                "label": RUNG_LABEL[rung],
                "constraints": [p["id"] for p in per_constraint if p["rung"] == rung],
                "lines": rung_lines[rung],
                "ms_per_400": round(rung_ms[rung], 3),
                "fires_on_real_data": rung_fires[rung],
                "faults_caught": rung_caught[rung],
                "implemented": True,
            }
        )
    for rung in ("R3", "R4"):
        rungs.append(
            {
                "rung": rung,
                "label": RUNG_LABEL[rung],
                "constraints": [],
                "lines": 0,
                "ms_per_400": None,
                "fires_on_real_data": None,
                "faults_caught": None,
                "implemented": False,
                "note": (
                    "measured in chapter 8 (entity_eval: 239 positives, precision/recall per arm)"
                    if rung == "R3"
                    else "not implemented: no version-level check exists in this repository"
                ),
            }
        )

    everything = silent(faults, None)
    findings = []
    if everything:
        findings.append(
            f"{len(everything)} of {len(faults)} faults fire no constraint even with the full set: "
            + ", ".join(sorted({f['kind'] for f in everything}))
        )
    redundant = [p["id"] for p in per_constraint if p["overlap_kinds"]]
    findings.append(
        "no constraint duplicates another's coverage"
        if not redundant
        else f"redundant coverage: {', '.join(redundant)}"
    )
    unexplained = [f["kind"] for f in faults if not schema.check(f["record"])]
    total_lost = 0
    for p in per_constraint:
        total_lost += p["silent_when_removed"]
    findings.append(
        "every fault is caught by exactly one constraint"
        if not unexplained and total_lost == len(faults) - len(everything)
        else f"faults needing more than one constraint or none: {sorted(set(unexplained))}"
    )

    result = {
        "constraints": per_constraint,
        "fault_kind_by_constraint": matrix,
        "rungs": rungs,
        "inputs": {"records": len(records), "faults": len(faults)},
        "findings": findings,
    }

    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(result: dict) -> str:
    p = result["constraints"]
    lines = [
        "# 第 2–3 章 · 五条约束的最小性与阶梯成本",
        "",
        f"真实记录 {result['inputs']['records']} 条，注入故障 {result['inputs']['faults']} 条，每条只破坏一件事。",
        "",
        "## 每一条约束的账",
        "",
        "| 约束 | 类 | 阶梯 | 级别 | 行数 | ms/400 条 | 真实数据触发 | 抓到故障 | 其中本类 | 拿掉后静默 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in p:
        lines.append(
            f"| {c['id']} | {c['kind']} | {c['rung']} | {c['severity']} | {c['lines']} | {c['ms_per_400']} | "
            f"{c['fires_on_real_data']} | {c['catches_faults']} | {c['catches_own_kind']} | {c['silent_when_removed']} |"
        )

    lines += ["", "## 故障类 × 约束（每格：抓到的条数）", "", "| 故障类 | " + " | ".join(c["id"] for c in p) + " |"]
    lines.append("|---" * (len(p) + 1) + "|")
    for kind, row in result["fault_kind_by_constraint"].items():
        lines.append(f"| {kind} | " + " | ".join(str(row[c["id"]]) for c in p) + " |")

    lines += ["", "## 阶梯", "", "| 阶梯 | 能看到什么 | 约束 | 行数 | ms/400 条 | 真实数据触发 | 抓到故障 | 状态 |", "|---|---|---|---|---|---|---|---|"]
    for r in result["rungs"]:
        status = "已实现" if r["implemented"] else "未实现"
        lines.append(
            f"| {r['rung']} | {r['label']} | {', '.join(r['constraints']) or '—'} | {r['lines']} | "
            f"{r['ms_per_400'] if r['ms_per_400'] is not None else '—'} | "
            f"{r['fires_on_real_data'] if r['fires_on_real_data'] is not None else '—'} | "
            f"{r['faults_caught'] if r['faults_caught'] is not None else '—'} | {status}: {r.get('note', '')} |"
        )

    lines += ["", "## 结论"] + [f"- {f}" for f in result["findings"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "2-minimal")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
