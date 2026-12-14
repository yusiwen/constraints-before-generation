#!/usr/bin/env python3
"""Chapter 13's two measurements: how much a batch drifts, and what a migration costs.

Two questions, both answerable with this repository's data.

1. DRIFT. The book pins its numbers to the golden copy published 2026-12-12. Fetch the
   same four-hundred-record sample again and compare: which LEIs are still there, which
   fields moved, and how far do the constraint counts travel? Running this once is what
   turns "data drifts" from a warning into a number.

   The second batch is fetched on demand (`--fetch`) and committed under
   `runs/13-drift/`, so the comparison itself needs no network - a gate step that calls
   an API is a gate step that fails for reasons unrelated to the book.

2. MIGRATION. The ontology changes from v1 (C1..C5) to v2 (C1..C6, adding a warning about
   missing registration numbers). Three strategies:

     full         re-run v2 over every record
     incremental  keep v1's verdicts and apply only the new constraint
     dual         keep v1's and v2's verdicts side by side, and pay for both

   The measurement that matters is whether incremental equals full. If it does, the
   migration is arithmetic and can be planned; where it does not, the difference is the
   exact set of records a team would silently get wrong by choosing the cheap path.

Run: `python3 -m cbg.drift --fetch`   (refresh the second batch, then compare)
     `python3 -m cbg.drift`          (compare the committed batches, offline)
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from . import extract as source
from . import schema
from .validate import Policy, decide

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs" / "13-drift"
BATCH_B = OUT / "batch-b.jsonl"
BATCH_B_META = OUT / "batch-b.meta.json"

# Fields compared for drift. Identity (lei) is the join key; the rest is what a chapter
# number could be resting on.
COMPARED = (
    "legalName",
    "entityStatus",
    "registrationStatus",
    "jurisdiction",
    "nextRenewalDate",
    "lastUpdateDate",
    "conformityFlag",
)


def fetch_batch() -> dict:
    """Fetch the same sample again and record which golden copy it came from."""
    # scripts/fetch-case.py has a hyphen in its name, so it is loaded by path rather than
    # imported. Reusing it keeps one sampler: a drift experiment that fetched a different
    # sample would measure nothing.
    import importlib.util

    spec = importlib.util.spec_from_file_location("cbg_fetch_case", ROOT / "scripts" / "fetch-case.py")
    if spec is None or spec.loader is None:
        raise SystemExit("drift: cannot load scripts/fetch-case.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records, publish = module.fetch_gleif()
    OUT.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    BATCH_B.write_text(body, encoding="utf-8")
    meta = {"goldenCopy": sorted(set(publish)), "records": len(records)}
    BATCH_B_META.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def load_batch_b() -> tuple[list[dict], dict]:
    if not BATCH_B.is_file():
        raise SystemExit(
            "drift: runs/13-drift/batch-b.jsonl is missing.\n"
            "  Fetch it once with:  python3 -m cbg.drift --fetch"
        )
    rows = [json.loads(line) for line in BATCH_B.read_text(encoding="utf-8").splitlines() if line.strip()]
    meta = json.loads(BATCH_B_META.read_text(encoding="utf-8")) if BATCH_B_META.is_file() else {}
    return rows, meta


def drift(a: list[dict], b: list[dict]) -> dict:
    by_a = {r["lei"]: r for r in a}
    by_b = {r["lei"]: r for r in b}
    common = sorted(set(by_a) & set(by_b))
    changed: Counter = Counter()
    examples = []
    for lei in common:
        ra, rb = by_a[lei], by_b[lei]
        diff = {}
        for f in COMPARED:
            if ra.get(f) != rb.get(f):
                diff[f] = [ra.get(f), rb.get(f)]
                changed[f] += 1
        if diff and len(examples) < 5:
            examples.append({"lei": lei, "changed": diff})

    firing_a = {c.id: sum(1 for r in a if c.check(r)) for c in schema.CONSTRAINTS}
    firing_b = {c.id: sum(1 for r in b if c.check(r)) for c in schema.CONSTRAINTS}

    return {
        "batch_a": len(a),
        "batch_b": len(b),
        "same_lei": len(common),
        "only_in_a": len(set(by_a) - set(by_b)),
        "only_in_b": len(set(by_b) - set(by_a)),
        "records_with_any_change": sum(
            1 for lei in common if any(by_a[lei].get(f) != by_b[lei].get(f) for f in COMPARED)
        ),
        "changed_by_field": dict(sorted(changed.items())),
        "constraint_firings_a": firing_a,
        "constraint_firings_b": firing_b,
        "firing_shift": {c: firing_b[c] - firing_a[c] for c in firing_a},
        "examples": examples,
    }


def apply_delta(r: dict, v1_state: str, new_verdicts: list) -> str:
    """The whole content of an incremental migration, in five lines.

    A rule that only *adds* a warning cannot overturn a refusal: a refused record stays
    refused, and everything else becomes uncertain. The moment a migration also changes an
    existing severity, or adds a constraint that reads a field another migration rewrote,
    this function stops being correct - which is why `migration()` below compares its
    output against a full recompute instead of trusting the reasoning.
    """
    if not new_verdicts:
        return v1_state
    return "refused" if v1_state == "refused" else "admitted_uncertain"


def migration(records: list[dict]) -> dict:
    """v1 = C1..C5. v2 adds C6: a record should carry a registration number (warn)."""

    def c6(r: dict) -> list:
        if r.get("registeredAs"):
            return []
        return [schema.Violation("C6", "completeness", "warn", "registeredAs", "no registration number")]

    policy = Policy()

    # full: v2 over every record
    full = []
    for r in records:
        violations = schema.check(r) + c6(r)
        full.append(decide(r, violations, policy).state)

    # incremental: v1 verdicts exist already; add C6's contribution only
    incremental = []
    for r in records:
        v1 = decide(r, schema.check(r), policy)
        incremental.append(apply_delta(r, v1.state, c6(r)))

    mismatches = [
        {"lei": records[i].get("lei"), "full": full[i], "incremental": incremental[i]}
        for i in range(len(records))
        if full[i] != incremental[i]
    ]

    # dual: store both verdicts. Cost measured in bytes, because that is what it costs.
    import json as _json

    dual_bytes = len(_json.dumps({"v1": incremental, "v2": full}).encode())
    single_bytes = len(_json.dumps(full).encode())

    return {
        "records": len(records),
        "full_counts": dict(Counter(full)),
        "incremental_counts": dict(Counter(incremental)),
        "mismatches": len(mismatches),
        "mismatch_examples": mismatches[:5],
        "dual_storage_bytes": dual_bytes,
        "single_storage_bytes": single_bytes,
        "dual_overhead": f"{dual_bytes / single_bytes:.2f}x",
    }


def run(out: Path, *, fetch: bool = False) -> dict:
    a = source.load_lease()
    if fetch:
        fetch_batch()
    b, meta = load_batch_b()
    result = {
        "drift": drift(a, b),
        "batch_b_meta": meta,
        "migration": migration(a),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    d, m = r["drift"], r["migration"]
    meta = r.get("batch_b_meta") or {}
    lines = [
        "# 第 13 章 · 一批数据漂多远，一次迁移花多少",
        "",
        f"批次 A（仓库内）{d['batch_a']} 条，批次 B（golden copy {', '.join(meta.get('goldenCopy', ['?']))}）{d['batch_b']} 条。",
        "",
        "## 漂移",
        "",
        "| 项 | 数值 |",
        "|---|---|",
        f"| 同一 LEI 仍在两批 | {d['same_lei']} |",
        f"| 只在 A | {d['only_in_a']} |",
        f"| 只在 B | {d['only_in_b']} |",
        f"| 至少一个字段变了 | {d['records_with_any_change']} |",
        "",
        "| 字段 | 变了多少条 |",
        "|---|---|",
    ]
    for f, n in d["changed_by_field"].items():
        lines.append(f"| {f} | {n} |")
    lines += ["", "| 约束 | A 触发 | B 触发 | 差 |", "|---|---|---|---|"]
    for c, n in d["constraint_firings_a"].items():
        lines.append(f"| {c} | {n} | {d['constraint_firings_b'][c]} | {d['firing_shift'][c]:+d} |")
    lines += [
        "",
        "## 迁移：v1 → v2（新增一条 warn）",
        "",
        f"- 全量重跑：{m['full_counts']}",
        f"- 增量：{m['incremental_counts']}",
        f"- **两者不一致的记录：{m['mismatches']} 条**",
        f"- 双版本并存的存储开销：{m['dual_overhead']}（{m['dual_storage_bytes']} B 对 {m['single_storage_bytes']} B）",
    ]
    if m["mismatch_examples"]:
        lines += ["", "不一致的例子："]
        for e in m["mismatch_examples"]:
            lines.append(f"- `{e['lei']}`: 全量 {e['full']} / 增量 {e['incremental']}")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--fetch", action="store_true", help="refetch batch B before comparing (network)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out, fetch=args.fetch)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
