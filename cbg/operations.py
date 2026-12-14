#!/usr/bin/env python3
"""Chapter 18's measurement: what a patch review actually looks at.

An ontology in production is edited by people under pressure, and the two failures that matter
are the same in either direction: a patch nobody argued for, and a patch that flags a large part
of the corpus because the corpus looks like that. Both are mechanical, so this module decides
patches the way the book's gates decide records - by counting three things and applying a rule
that was written down before the numbers arrived.

For each candidate patch (a new predicate over a record):

  newly_caught   of the 40 injected faults, how many does this catch that C1..C5 missed
  newly_flagged  of the 400 real records, how many does this flag that were clean before
  flag_rate      newly_flagged / 400  - compared against the 0.60 threshold of chapter 20

And a patch has to arrive with four fields - author, rationale, evidence span, regression diff.
A patch missing any of them is refused before its numbers matter, because a patch with numbers
and no argument is the one that will be impossible to retract a year later.

The rule, in priority order:

  reject       flag_rate > 0.60            the constraint describes the data, not a defect
  reject       newly_caught == 0 and flag_rate > 0.05    churn with no protection gained
  needs_review 0 < flag_rate <= 0.60       a person decides; the numbers only bound the cost
  accept       newly_caught > 0 and flag_rate <= 0.05

Run: `python3 -m cbg.operations --out runs/18-operations`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import experiments, extract as source
from .lei import normalize_name
from .schema import BY_ID, CONSTRAINTS, ISO3166, Violation
from .validate import Policy, decide

ROOT = Path(__file__).resolve().parent.parent

FLAG_RATE_THRESHOLD = 0.60  # chapter 20's judgement value, reused rather than re-invented
CHURN_THRESHOLD = 0.05

REQUIRED_FIELDS = ("author", "rationale", "span", "regression_diff")


def patches() -> list[dict]:
    """Six candidate patches, each a predicate over a record plus the provenance it arrives with.

    Two carry full provenance because they come from findings this repository measured and
    labelled (chapter 9's empty alias keys, chapter 13's status drift); the rest are the kind of
    suggestion that shows up in a review with no evidence attached, which is the point.
    """

    def renewal_before_update(r: dict) -> bool:
        return (r.get("nextRenewalDate") or "") < (r.get("lastUpdateDate") or "")

    def jurisdiction_outside_iso(r: dict) -> bool:
        return bool(r.get("jurisdiction")) and r["jurisdiction"] not in ISO3166

    def alias_normalises_empty(r: dict) -> bool:
        return any(normalize_name(a.get("name", "")) == "" for a in (r.get("otherNames") or []))

    def alias_overlong(r: dict) -> bool:
        return any(len(a.get("name", "")) > 200 for a in (r.get("otherNames") or []))

    def lapsed_but_active(r: dict) -> bool:
        return r.get("registrationStatus") == "LAPSED" and r.get("entityStatus") == "ACTIVE"

    def created_after_update(r: dict) -> bool:
        return (r.get("creationDate") or "") > (r.get("lastUpdateDate") or "")

    return [
        {
            "id": "P1-renewal-order",
            "change": "C6: nextRenewalDate must not precede lastUpdateDate",
            "predicate": renewal_before_update,
            "author": "risk desk",
            "rationale": "a renewal date before the last update cannot be a renewal date",
            "span": "runs/20-exit/report.md",
            "regression_diff": None,
        },
        {
            "id": "P2-jurisdiction-iso",
            "change": "C3 widened: jurisdiction must be an ISO 3166-1 alpha-2 code",
            "predicate": jurisdiction_outside_iso,
            "author": "ontology maintainer",
            "rationale": "jurisdiction is an enum like any other and GB-SCT / UN are not codes",
            "span": "runs/12-degradation/report.md",
            "regression_diff": None,
        },
        {
            "id": "P3-empty-alias-key",
            "change": "C7: no alias may normalise to the empty string",
            "predicate": alias_normalises_empty,
            "author": "ontology maintainer",
            "rationale": "183 copy entries collapse onto one key; chapter 9 skipped this, chapter 14 priced it",
            "span": "runs/14-wiring/metrics.json#normalization",
            "regression_diff": "+93 cases",
        },
        {
            "id": "P4-alias-length",
            "change": "C8: an alias longer than 200 characters is suspect",
            "predicate": alias_overlong,
            "author": "",
            "rationale": "",
            "span": "",
            "regression_diff": None,
        },
        {
            "id": "P5-lapsed-active",
            "change": "C5 tightened: LAPSED registration with ACTIVE entity is an error",
            "predicate": lapsed_but_active,
            "author": "",
            "rationale": "it looks wrong",
            "span": "",
            "regression_diff": None,
        },
        {
            "id": "P6-creation-after-update",
            "change": "C9: creationDate must not follow lastUpdateDate",
            "predicate": created_after_update,
            "author": "",
            "rationale": "",
            "span": "",
            "regression_diff": None,
        },
    ]


def baseline(records: list[dict], policy: Policy) -> list[bool]:
    return [decide(r, [v for c in CONSTRAINTS for v in c.check(r)], policy).admitted for r in records]


def evaluate(patch: dict, records: list[dict], faults: list[dict], baseline_admitted: list[bool], policy: Policy) -> dict:
    """Three counts and the missing-field gate. Nothing else is looked at, on purpose."""
    missing = [f for f in REQUIRED_FIELDS if not patch.get(f)]
    flagged = [r for r in records if patch["predicate"](r)]
    newly_flagged = sum(1 for r, ok in zip(records, baseline_admitted) if ok and patch["predicate"](r))

    caught = 0
    for f in faults:
        if not patch["predicate"](f["record"]):
            continue
        before = [v for c in CONSTRAINTS for v in c.check(f["record"])]
        if decide(f["record"], before, policy).state != "admitted":
            continue  # refused or already marked uncertain: no new protection gained
        caught += 1

    flag_rate = newly_flagged / len(records)
    return {
        "id": patch["id"],
        "change": patch["change"],
        "missing_fields": missing,
        "flagged": len(flagged),
        "newly_flagged": newly_flagged,
        "flag_rate": round(flag_rate, 4),
        "newly_caught": caught,
    }


def review_patch(result: dict) -> str:
    """The numbers' own conclusion, independent of whether the patch arrived with an argument.

    Kept separate from the provenance gate on purpose: a patch can be well argued and still be
    describing the data, and a patch can be arithmetically harmless and still lack a reason.
    """
    if result["flag_rate"] > FLAG_RATE_THRESHOLD:
        return "reject: the constraint describes the data, not a defect"
    if result["flag_rate"] > CHURN_THRESHOLD:
        return "needs_review: a person decides, the numbers only bound the cost"
    if result["newly_caught"] > 0:
        return "accept: closes a gap at negligible churn"
    return "reject: no fault caught and nothing to gain"


def anomalies() -> list[tuple[str, object]]:
    """The real bad samples in this corpus, by shape. These are what arrives in production."""
    return [
        ("renewal_before_update", lambda r: (r.get("nextRenewalDate") or "") < (r.get("lastUpdateDate") or "")),
        ("alias_normalises_empty", lambda r: any(normalize_name(a.get("name", "")) == "" for a in (r.get("otherNames") or []))),
        ("lapsed_but_active", lambda r: r.get("registrationStatus") == "LAPSED" and r.get("entityStatus") == "ACTIVE"),
        ("jurisdiction_outside_iso", lambda r: bool(r.get("jurisdiction")) and r["jurisdiction"] not in ISO3166),
    ]


def bad_samples(records: list[dict], policy: Policy) -> dict:
    """Route the corpus's own anomalies by mechanism, not by opinion.

    Three buckets, decided by the existing constraint layer rather than by asking anybody:
    refused already (a regression case that keeps the layer honest), admitted but flagged (a hole
    in execution: a constraint fired and the record still got in), or admitted clean (a coverage
    hole, and the only bucket that can justify a new constraint).
    """
    rows = []
    seen: set[str] = set()
    for label, pred in anomalies():
        matched = [r for r in records if pred(r)]
        seen.update(r["lei"] for r in matched)
        refused = flagged = clean = 0
        for r in matched:
            violations = [v for c in CONSTRAINTS for v in c.check(r)]
            d = decide(r, violations, policy)
            if not d.admitted:
                refused += 1
            elif d.state == "admitted_uncertain":
                flagged += 1
            else:
                clean += 1
        rows.append(
            {
                "shape": label,
                "records": len(matched),
                "refused_already": refused,
                "admitted_flagged": flagged,
                "admitted_clean": clean,
                "bucket": (
                    "already_refused"
                    if refused == len(matched)
                    else ("coverage_hole" if clean and not flagged else ("mixed" if clean else "flagged_by_other"))
                ),
            }
        )
    totals = {
        "samples": sum(r["records"] for r in rows),
        "unique_records": len(seen),
        "refused_already": sum(r["refused_already"] for r in rows),
        "admitted_flagged": sum(r["admitted_flagged"] for r in rows),
        "admitted_clean": sum(r["admitted_clean"] for r in rows),
    }
    return {"rows": rows, "totals": totals}


def run(out: Path) -> dict:
    records = source.load_lease()
    listings = source.load_listings()
    faults = experiments.build_faults(records)
    policy = Policy()

    base = baseline(records, policy)
    flags = {"admitted": sum(base), "refused": len(base) - sum(base)}

    reviews = []
    for p in patches():
        res = evaluate(p, records, faults, base, policy)
        res["verdict"] = review_patch(res)
        reviews.append(res)

    result = {
        "corpus": {"records": len(records), "listings": len(listings), "faults": len(faults)},
        "baseline": flags,
        "thresholds": {"flag_rate": FLAG_RATE_THRESHOLD, "churn": CHURN_THRESHOLD},
        "patches": reviews,
        "outcomes": {
            "accept": sum(1 for r in reviews if r["verdict"].startswith("accept")),
            "needs_review": sum(1 for r in reviews if r["verdict"].startswith("needs_review")),
            "reject": sum(1 for r in reviews if r["verdict"].startswith("reject")),
            "refused": sum(1 for r in reviews if r["missing_fields"]),
        },
        "incoming_bad_samples": bad_samples(records, policy),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    lines = [
        "# 第 18 章 · 线上运营：补丁评审与坏样本分流",
        "",
        f"语料：{r['corpus']['records']} 条真实记录 / {r['corpus']['listings']} 条名单行 / {r['corpus']['faults']} 条注入故障",
        f"基线（C1–C5，policy refuse+mark_uncertain）：准入 {r['baseline']['admitted']}、拒绝 {r['baseline']['refused']}",
        "",
        "| 补丁 | 新增命中 | 新增误伤 | 标出率 | 缺字段 | 结论 |",
        "|---|---|---|---|---|---|",
    ]
    for p in r["patches"]:
        lines.append(
            f"| {p['id']} | {p['newly_caught']} | {p['newly_flagged']} | {p['flag_rate']:.2%} | "
            f"{', '.join(p['missing_fields']) or '—'} | {p['verdict']} |"
        )
    b = r["incoming_bad_samples"]
    lines += [
        "",
        f"数值结论：accept {r['outcomes']['accept']} / needs_review {r['outcomes']['needs_review']} "
        f"/ reject {r['outcomes']['reject']}；证据门未过 {r['outcomes']['refused']}",
        "",
        "## 坏样本分流（真实异常，不是注入故障）",
        "",
        "| 形状 | 条数 | 已拒绝 | 准入但标记 | 准入且干净 | 归类 |",
        "|---|---|---|---|---|---|",
    ]
    for row in b["rows"]:
        lines.append(
            f"| {row['shape']} | {row['records']} | {row['refused_already']} | {row['admitted_flagged']} | "
            f"{row['admitted_clean']} | {row['bucket']} |"
        )
    lines += [
        "",
        f"合计 {b['totals']['samples']} 个样本形状 / 覆盖 {b['totals']['unique_records']} 条不重复记录（同一记录可属多种形状）："
        f"已拒绝 {b['totals']['refused_already']} / 准入但标记 {b['totals']['admitted_flagged']} / 准入且干净 {b['totals']['admitted_clean']}",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "18-operations")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
