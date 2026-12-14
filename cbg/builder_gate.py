#!/usr/bin/env python3
"""Chapter 7's measurement: the gate a model-authored ontology has to pass.

The chapter's claim is that a model is a candidate generator and a ranker, never an
arbiter. That splits the work in two: proposing rules (the model's job, and the part
this repository cannot measure, because there is no model client) and deciding which
proposals are admissible (a gate, and that part is entirely mechanical).

This module implements the gate and runs it over a fixture of ten candidate rules. The
fixture is hand-written, and it says so in the output: it is not model output, it is a
set of rules shaped like the ones a model produces - plausible, locally sensible, and
wrong in six characteristic ways. Writing them by hand is the honest option; inventing
model transcripts would be exactly the failure this book argues against.

Each candidate is judged by six detectors, all computed:

  vacuous       fires on no real record, so it can never fail and never be proven
  rare          fires on one or two records: that is constant matching wearing a rule's
                clothes, and it will not survive the next data refresh
  over_refusal  fires on half the records or more: the rule is probably describing a
                lawfully common state (chapter 19's renewal rule refuses 42%)
  redundant     its hit set is >= 90% identical to an existing constraint's: it adds
                sentences, not information
  undecidable   raises or returns unknown on >= 10% of records: the field it wants does
                not exist often enough to decide with
  localised     every record it fires on shares one value in some *other* field: the rule
                is about a slice, not about the data

Run: `python3 -m cbg.builder_gate --out runs/7-builder-gate`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import extract as source
from . import schema

ROOT = Path(__file__).resolve().parent.parent


class Undecidable(Exception):
    pass


def _name(r: dict) -> str:
    return (r.get("legalName") or "")


def _country(r: dict) -> str | None:
    return (r.get("legalAddress") or {}).get("country")


def _jurisdiction(r: dict) -> str | None:
    return r.get("jurisdiction")


# Ten candidates, each shaped like something a model would propose: short, plausible,
# and drawn from the data's surface rather than its semantics.
CANDIDATES = [
    {
        "id": "P1",
        "statement": "Every LEI is exactly 20 characters.",
        "field": "lei",
        "predicate": lambda r: len(str(r.get("lei") or "")) != 20,
    },
    {
        "id": "P2",
        "statement": "A GB legal name must contain the word FUND.",
        "field": "legalName",
        "predicate": lambda r: _country(r) == "GB" and "FUND" not in _name(r).upper(),
    },
    {
        "id": "P3",
        "statement": "The next renewal date must not precede the last update date.",
        "field": "nextRenewalDate",
        "predicate": lambda r: (r.get("nextRenewalDate") or "") < (r.get("lastUpdateDate") or ""),
    },
    {
        "id": "P4",
        "statement": "Legal names must not be empty.",
        "field": "legalName",
        "predicate": lambda r: not _name(r).strip(),
    },
    {
        "id": "P5",
        "statement": "A jurisdiction must match the legal-address country.",
        "field": "jurisdiction",
        "predicate": lambda r: _jurisdiction(r) != _country(r),
    },
    {
        "id": "P6",
        "statement": "Records must carry a managing LOU.",
        "field": "managingLou",
        "predicate": lambda r: (
            r["managingLou"].strip() == "" if "managingLou" in r else (_ for _ in ()).throw(Undecidable("no managingLou field"))
        ),
    },
    {
        "id": "P7",
        "statement": "Cyrillic names must also carry a Latin alias.",
        "field": "otherNames",
        "predicate": lambda r: any("\u0400" <= ch <= "\u04ff" for ch in _name(r))
        and not any(all(ord(c) < 128 for c in n["name"]) for n in r.get("otherNames") or []),
    },
    {
        "id": "P8",
        "statement": "A GmbH must have a registered court in its name.",
        "field": "legalName",
        "predicate": lambda r: _country(r) == "DE" and "GMBH" in _name(r).upper() and "GERICHT" not in _name(r).upper(),
    },
    {
        "id": "P9",
        "statement": "Registration status must be one of the published set.",
        "field": "registrationStatus",
        "predicate": lambda r: r.get("registrationStatus") not in schema.REGISTRATION_STATUS,
    },
    {
        "id": "P11",
        "statement": "Every record must carry a registration number.",
        "field": "registeredAs",
        "predicate": lambda r: not r.get("registeredAs"),
    },
    {
        "id": "P12",
        "statement": "A record declared by the entity alone must state at least one alias.",
        "field": "corroborationLevel",
        "predicate": lambda r: r.get("corroborationLevel") == "ENTITY_SUPPLIED_ONLY" and not r.get("otherNames"),
    },
    {
        "id": "P10",
        "statement": "The legal form must appear in the legal name.",
        "field": "legalName",
        "predicate": lambda r: bool(r.get("legalForm"))
        and str(r["legalForm"]).upper() not in _name(r).upper(),
    },
]

FIELDS_TO_CHECK_LOCALISATION = ("jurisdiction", "entityStatus", "registrationStatus", "category", "corroborationLevel")


def hit_set(records: list[dict], predicate) -> tuple[set[int], int]:
    """Indices the rule fires on, plus how many records it could not decide."""
    hits: set[int] = set()
    undecided = 0
    for i, r in enumerate(records):
        try:
            value = predicate(r)
        except (Undecidable, KeyError, TypeError):
            undecided += 1
            continue
        if value is None:
            undecided += 1
        elif value:
            hits.add(i)
    return hits, undecided


def jaccard(a: set[int], b: set[int]) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def localisation(records: list[dict], hits: set[int], own_field: str) -> tuple[str, str] | None:
    """Is this rule really about one slice of the data?

    Two guards, both learned by watching this detector misfire. A field that takes one
    value across the whole dataset cannot distinguish anything (this slice is 100%
    ACTIVE by construction), and the field the rule itself references is not evidence
    of localisation - a rule about registration numbers is allowed to look at them.
    """
    for field in FIELDS_TO_CHECK_LOCALISATION:
        if field == own_field:
            continue
        dataset_values = {r.get(field) for r in records}
        if len(dataset_values) < 2:
            continue
        hit_values = {records[i].get(field) for i in hits}
        if len(hit_values) == 1 and None not in hit_values:
            return field, str(next(iter(hit_values)))
    return None


def run(out: Path) -> dict:
    records = source.load_lease()
    n = len(records)

    existing = {}
    for c in schema.CONSTRAINTS:
        hits, _ = hit_set(records, lambda r, c=c: bool(c.check(r)))
        existing[c.id] = hits

    judged = []
    for cand in CANDIDATES:
        hits, undecided = hit_set(records, cand["predicate"])
        flags = []
        hard = []
        if not hits and not undecided:
            flags.append(("vacuous", "fires on no real record: it can never fail"))
        if 0 < len(hits) <= 2:
            flags.append(("rare", f"fires on {len(hits)} record(s): constant matching, not a rule"))
        if len(hits) >= 0.5 * n:
            flags.append(("over_refusal", f"fires on {len(hits)}/{n}: describing a lawful common state"))
        if undecided >= 0.1 * n:
            flags.append(("undecidable", f"cannot decide {undecided}/{n}: the field is not there often enough"))
        best = max(((jaccard(hits, ex), cid) for cid, ex in existing.items()), default=(0.0, None))
        if hits and best[0] >= 0.9:
            flags.append(("redundant", f"hit set {best[0]:.2f} identical to {best[1]}: adds sentences, not information"))
        loc = localisation(records, hits, cand["field"])
        if loc and len(hits) >= 3:
            flags.append(("localised", f"every hit shares {loc[0]}={loc[1]}: the rule is about a slice"))

        HARD = {"vacuous", "undecidable", "redundant", "over_refusal"}
        verdict = "reject" if any(f[0] in HARD for f in flags) else ("needs_review" if flags else "admit")
        judged.append(
            {
                "id": cand["id"],
                "statement": cand["statement"],
                "field": cand["field"],
                "fires": len(hits),
                "undecided": undecided,
                "flags": [f[0] for f in flags],
                "reasons": [f[1] for f in flags],
                "verdict": verdict,
            }
        )

    admitted = [j for j in judged if j["verdict"] == "admit"]
    review = [j for j in judged if j["verdict"] == "needs_review"]
    result = {
        "records": n,
        "candidates": judged,
        "summary": {
            "proposed": len(judged),
            "admitted": len(admitted),
            "needs_review": len(review),
            "rejected": len(judged) - len(admitted) - len(review),
            "by_flag": {
                flag: sum(1 for j in judged if flag in j["flags"])
                for flag in ("vacuous", "rare", "over_refusal", "undecidable", "redundant", "localised")
            },
            "human_review_load_before": len(judged),
            "human_review_load_after": len(admitted) + len(review),
        },
        "fixture_note": (
            "these ten candidates are hand-written to look like model output; the repository has no "
            "model client, so nothing here is a model transcript"
        ),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    s = r["summary"]
    lines = [
        "# 第 7 章 · 候选规则的机械闸门",
        "",
        f"{r['records']} 条真实记录上跑 {s['proposed']} 条候选规则。",
        "",
        f"**准入 {s['admitted']} 条，需人工复核 {s['needs_review']} 条，机械退回 {s['rejected']} 条**；"
        f"人工要读的从 {s['human_review_load_before']} 条降到 {s['human_review_load_after']} 条。",
        "",
        "| 候选 | 陈述 | 触发 | 无法判定 | 标记 | 判定 |",
        "|---|---|---|---|---|---|",
    ]
    for j in r["candidates"]:
        lines.append(
            f"| {j['id']} | {j['statement']} | {j['fires']} | {j['undecided']} | "
            f"{', '.join(j['flags']) or '—'} | {j['verdict']} |"
        )
    lines += ["", "## 六种偏差各被退回几条", "", "| 偏差 | 条数 |", "|---|---|"]
    for k, v in s["by_flag"].items():
        lines.append(f"| {k} | {v} |")
    lines += ["", "## 退回理由", ""]
    for j in r["candidates"]:
        for reason in j["reasons"]:
            lines.append(f"- **{j['id']}**: {reason}")
    lines += ["", f"> 夹具说明：{r['fixture_note']}"]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "7-builder-gate")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
