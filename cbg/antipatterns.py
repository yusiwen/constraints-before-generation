#!/usr/bin/env python3
"""Chapter 19's five minimal reproductions: ways the method makes things worse.

Each scenario is a small, deterministic run that produces one number you can
argue with. The point is not that these failure modes exist - everybody knows
systems fail - but that each one is cheap to reproduce and expensive to notice.

  1 coverage_gap    the constraint set looks complete because the fault set was
                    written from it. Add one fault kind nobody anticipated and
                    nothing fires.
  2 collateral      a rule that is correct in principle refuses 42% of legal
                    records. Strictness is not safety.
  3 denominators    the same system reports "40/40 blocked" and "0 refusals"
                    without either number being wrong.
  4 silent_infra    the normaliser, the checksum, the ordering - infrastructure
                    that fails quietly and looks like "no match".
  5 gold_dependent  the same matcher scores 1.000 or 0.083 depending on who
                    wrote the labels, with no code change in between.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from . import extract, schema
from .experiments import build_faults
from .lei import normalize_name, normalize_v3
from .validate import Policy, decide

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261212


def _count_packet_matcher(pairs: list[dict], gold: dict[str, str], norm) -> dict:
    tp = fp = fn = tn = 0
    for p in pairs:
        hit = norm(p["left"]["name"]) == norm(p["right"]["name"])
        same = gold[p["id"]] == "SAME"
        if hit and same:
            tp += 1
        elif hit and not same:
            fp += 1
        elif same:
            fn += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": None if precision is None else round(precision, 4),
        "recall": None if recall is None else round(recall, 4),
    }


def s1_coverage_gap(records: list[dict]) -> dict:
    """Five kinds are caught because the fault set was written from them."""
    faults = build_faults(records)
    caught = sum(1 for f in faults if schema.check(f["record"]))
    # A sixth kind nobody would have written a constraint for: give a record
    # another real company's legal name. Everything about it is well formed.
    clean = [r for r in records if not schema.check(r)]
    rng = random.Random(SEED)
    rng.shuffle(clean)
    unanticipated = []
    for a, b in zip(clean, clean[1:]):
        broken = json.loads(json.dumps(a))
        broken["legalName"] = b["legalName"]
        broken["lei"] = b["lei"]
        broken["registeredAs"] = b["registeredAs"]
        unanticipated.append({"record": broken, "noticed": bool(schema.check(broken))})
    noticed = sum(1 for u in unanticipated if u["noticed"])
    return {
        "written_faults": len(faults),
        "written_faults_caught": caught,
        "unanticipated_faults": len(unanticipated),
        "unanticipated_faults_caught": noticed,
        "reading": "the five kinds are caught because they were written as the "
        "complement of the five constraints; a wrong-but-well-formed name is caught "
        "by nothing, and that is the class that reaches production.",
    }


def s2_collateral(records: list[dict]) -> dict:
    """Two plausible rules that refuse legal records."""
    strict_c5 = Policy(on_error="refuse", on_warn="refuse")
    c5_refused = sum(1 for r in records if decide(r, schema.check(r), strict_c5).state == "refused")

    renewal_refused = 0
    for r in records:
        nxt, last = r.get("nextRenewalDate"), r.get("lastUpdateDate")
        if nxt and last and nxt < last:
            renewal_refused += 1
    return {
        "records": len(records),
        "c5_as_error_refused": c5_refused,
        "c5_share": round(c5_refused / len(records), 4),
        "renewal_rule_refused": renewal_refused,
        "renewal_share": round(renewal_refused / len(records), 4),
        "reading": "both rules are defensible and both condemn records that are "
        "legal: an unrenewed registration and a renewal deadline in the past are "
        "facts. Strictness buys nothing except a smaller denominator.",
    }


def s3_denominators(records: list[dict]) -> dict:
    """Four true numbers about one system, and the ratio each invites."""
    faults = build_faults(records)
    policy = Policy()
    blocked = sum(
        1 for f in faults if decide(f["record"], schema.check(f["record"]), policy).state != "admitted"
    )
    silent = len(faults) - blocked
    refused_real = sum(1 for r in records if decide(r, schema.check(r), policy).state == "refused")
    flagged_real = sum(1 for r in records if decide(r, schema.check(r), policy).state == "admitted_uncertain")
    return {
        "faults_blocked": blocked,
        "faults_total": len(faults),
        "faults_silently_admitted": silent,
        "real_refused": refused_real,
        "real_flagged": flagged_real,
        "real_records": len(records),
        "faults_as_share_of_records": round(len(faults) / len(records), 4),
        "reading": "'40/40 blocked' and '0 refusals on real data' are both true of "
        "this system. Picking one is how a report becomes a claim.",
    }


def s4_silent_infra(records: list[dict], listings: list[dict]) -> dict:
    """The empty string, and the ordering bug, both look like 'no result'."""
    empty_v1 = sum(1 for r in records if normalize_name(r["legalName"]) == "")
    empty_v3 = sum(1 for r in records if normalize_v3(r["legalName"]) == "")
    # If the other side had a single empty name, every empty record would match it.
    collided = sum(
        1
        for r in records
        if normalize_name(r["legalName"]) == "" and normalize_name("") == ""
    )
    empty_listing_names = sum(1 for l in listings if normalize_name(l["name"]) == "")
    return {
        "records": len(records),
        "empty_after_v1": empty_v1,
        "empty_after_v3": empty_v3,
        "records_that_would_match_a_single_empty_listing": collided,
        "listings_with_empty_normalised_name": empty_listing_names,
        "reading": "v1 turns 91 names into the empty string; the only reason that "
        "did not become 91 false matches is that the other side happens to contain "
        "no empty name. Safety by coincidence does not survive the next source.",
    }


def s5_gold_dependent(records: list[dict]) -> dict:
    """Same matcher, two gold sets, two verdicts."""
    packet_path = ROOT / "annotation" / "packet.jsonl"
    labels_path = ROOT / "annotation" / "labels-raterA.jsonl"
    if not packet_path.exists() or not labels_path.exists():
        return {"skipped": "annotation round artefacts are not present"}
    pairs = [json.loads(l) for l in packet_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    labels = {json.loads(l)["id"]: json.loads(l)["label"] for l in labels_path.read_text(encoding="utf-8").splitlines() if l.strip()}
    against_rater_a = _count_packet_matcher(pairs, labels, normalize_v3)
    # Gold derived from the matcher itself: the tautology that always scores 1.000.
    self_gold = {
        p["id"]: "SAME" if normalize_v3(p["left"]["name"]) == normalize_v3(p["right"]["name"]) else "DIFFERENT"
        for p in pairs
    }
    against_self = _count_packet_matcher(pairs, self_gold, normalize_v3)
    return {
        "pairs": len(pairs),
        "against_rater_a": against_rater_a,
        "against_self_derived_gold": against_self,
        "reading": "identical code, identical data: 1.000 precision against a gold "
        "set copied from itself, and a very different number against someone else's "
        "labels. A gold set is a claim, not a source of truth.",
    }


def run(out: Path) -> dict:
    records = extract.load_lease()
    listings = extract.load_listings()
    result = {
        "seed": SEED,
        "s1_coverage_gap": s1_coverage_gap(records),
        "s2_collateral": s2_collateral(records),
        "s3_denominators": s3_denominators(records),
        "s4_silent_infra": s4_silent_infra(records, listings),
        "s5_gold_dependent": s5_gold_dependent(records),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = ["# Chapter 19 · 五个反例的最小复现", ""]
    s1 = result["s1_coverage_gap"]
    lines += [
        "## 反例一 · 完备性幻觉",
        "",
        f"写出来的故障 {s1['written_faults']} 条，被约束抓到 {s1['written_faults_caught']} 条；"
        f"没预料到的故障（换成另一家真实公司的名字）{s1['unanticipated_faults']} 条，抓到 "
        f"{s1['unanticipated_faults_caught']} 条。",
        "",
    ]
    s2 = result["s2_collateral"]
    lines += [
        "## 反例二 · 误伤合法数据",
        "",
        f"C5 改成 error：拒绝 {s2['c5_as_error_refused']}/{s2['records']}（{s2['c5_share']:.2%}）；"
        f"「续期截止日必须晚于最后更新日」条规则：拒绝 {s2['renewal_rule_refused']}/{s2['records']}"
        f"（{s2['renewal_share']:.2%}）。",
        "",
    ]
    s3 = result["s3_denominators"]
    lines += [
        "## 反例三 · 两个分母",
        "",
        f"注入故障挡住 {s3['faults_blocked']}/{s3['faults_total']}；真实数据拒绝 "
        f"{s3['real_refused']}/{s3['real_records']}、标记 {s3['real_flagged']}。"
        f"按记录算，{s3['faults_total']} 条故障只占 {s3['faults_as_share_of_records']:.0%}。",
        "",
    ]
    s4 = result["s4_silent_infra"]
    lines += [
        "## 反例四 · 基础设施静默失效",
        "",
        f"v1 归一化把 {s4['empty_after_v1']} 条名字压成空串，v3 是 {s4['empty_after_v3']} 条；"
        f"对面只要有一条空名字，这 {s4['records_that_would_match_a_single_empty_listing']} 条会同时命中它"
        f"（实测对面空名字 {s4['listings_with_empty_normalised_name']} 条）。",
        "",
    ]
    s5 = result["s5_gold_dependent"]
    if "skipped" in s5:
        lines += ["## 反例五 · 真值集不可判", "", s5["skipped"], ""]
    else:
        lines += [
            "## 反例五 · 真值集决定结论",
            "",
            f"同一个匹配器（归一化后逐字相等）：对 rater A 的标签，精确率 "
            f"{s5['against_rater_a']['precision']}、召回 {s5['against_rater_a']['recall']}；"
            f"对从它自己输出抄来的真值，精确率 {s5['against_self_derived_gold']['precision']}、"
            f"召回 {s5['against_self_derived_gold']['recall']}。",
            "",
        ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "19-antipatterns")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
