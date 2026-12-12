#!/usr/bin/env python3
"""Batch 0 entry point: run the case, write the artefacts, print the numbers.

    python3 -m cbg.run                      # full run into runs/0-batch0/
    python3 -m cbg.run --without-ontology   # the ablation arm, same suite
    python3 -m cbg.run --out runs/x --quiet

Artefacts are the only thing the book is allowed to quote:

    metrics.json   counts and per-constraint breakdown
    ledger.json    cost and latency, per record and per thousand
    violations.jsonl    every violation found in the untouched public slice
    report.md     a human-readable digest of the above
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

from . import experiments, extract
from .pipeline import run
from .validate import Policy

ROOT = Path(__file__).resolve().parent.parent


def ledger_entry(name: str, elapsed: float, records: int, extra: dict | None = None) -> dict:
    per_record_ms = elapsed / max(records, 1) * 1000
    entry = {
        "step": name,
        "records": records,
        "elapsed_s": round(elapsed, 3),
        "ms_per_record": round(per_record_ms, 3),
        "records_per_minute": round(records / elapsed * 60, 1) if elapsed else None,
        "seconds_per_1000_records": round(per_record_ms * 1000 / 1000, 2),
    }
    if extra:
        entry.update(extra)
    return entry


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "0-batch0")
    ap.add_argument("--without-ontology", action="store_true")
    ap.add_argument("--on-error", default="refuse", choices=["refuse", "drop", "mark_uncertain", "accept"])
    ap.add_argument("--on-warn", default="mark_uncertain", choices=["refuse", "drop", "mark_uncertain", "accept"])
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    policy = Policy(on_error=args.on_error, on_warn=args.on_warn)

    t0 = time.perf_counter()
    records = extract.load_lease()
    listings = extract.load_listings()
    load_s = time.perf_counter() - t0

    arm = "without_ontology" if args.without_ontology else "with_ontology"
    t1 = time.perf_counter()
    result = run(
        records,
        listings,
        use_ontology=not args.without_ontology,
        policy=policy,
        db_path=out / f"case-{arm}.sqlite",
        run_id=arm,
    )
    run_s = time.perf_counter() - t1

    t2 = time.perf_counter()
    ablation = None if args.without_ontology else experiments.ablation(records, listings, policy=policy)
    ablation_s = time.perf_counter() - t2

    metrics = {
        "arm": arm,
        "source": json.loads((ROOT / "data" / "case" / "manifest.json").read_text(encoding="utf-8")),
        "run": result.as_dict(),
        "ablation": ablation,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    ledger = {
        "host": f"{platform.machine()} {platform.system()}",
        "python": platform.python_version(),
        "steps": [
            ledger_entry("load", load_s, len(records), {"listings": len(listings)}),
            ledger_entry("pipeline", run_s, len(records)),
            ledger_entry("ablation", ablation_s, len(records) * 4 if ablation else 0),
        ],
    }
    (out / "ledger.json").write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rows = []
    for rec, dec in zip(result.records, result.decisions):
        for v in dec.violations:
            rows.append(
                {
                    "lei": rec.get("lei"),
                    "legalName": rec.get("legalName"),
                    "constraint": v.constraint,
                    "kind": v.kind,
                    "severity": v.severity,
                    "field": v.field,
                    "detail": v.detail,
                    "state": dec.state,
                    "span": rec.get("spans", {}).get(v.field.split(".")[0], ""),
                }
            )
    with (out / "violations.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    r = result.as_dict()
    lines = [
        f"# Batch 0 · arm `{arm}`",
        "",
        f"- records: {r['records']}",
        f"- admitted: {r['admitted']}  flagged: {r['admitted_uncertain']}  "
        f"refused: {r['refused']}  dropped: {r['dropped']}",
        f"- violations: {r['violations']} {r['violations_by_constraint']}",
        f"- listing matches visible to queries: {r['listing_matches_visible']}",
        f"- silent-admission share: {r['share_silently_admitted']:.4f}",
        f"- {r['ms_per_record_median']} ms/record median, p95 {r['ms_per_record_p95']} ms",
        "",
    ]
    if ablation:
        a = ablation["arms"]
        wo, wi = a["without_ontology"], a["with_ontology"]
        lines += [
            "## Ablation on injected faults",
            "",
            "| arm | faults | silently admitted | refused | flagged |",
            "|---|---|---|---|---|",
            f"| without ontology | {wo['faults']} | {wo['silently_admitted']} | {wo['refused_or_dropped']} | {wo['flagged']} |",
            f"| with ontology | {wi['faults']} | {wi['silently_admitted']} | {wi['refused_or_dropped']} | {wi['flagged']} |",
            "",
            f"Faults that no constraint noticed: {ablation['faults_no_constraint_noticed']}",
            "",
            "### Per kind (with ontology)",
            "",
            "| kind | n | silent | refused | flagged |",
            "|---|---|---|---|---|",
        ]
        for kind, b in wi["per_kind"].items():
            lines.append(f"| {kind} | {b['n']} | {b['silent']} | {b['refused']} | {b['flagged']} |")
        lines.append("")

    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    if not args.quiet:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
