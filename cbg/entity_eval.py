#!/usr/bin/env python3
"""Chapter 8's evaluation: can a matcher recover the relations the registry states?

Why this and not a human-labelled cross-source set: OFAC carries no LEI and no
registration number, so a cross-source pair has no shared identifier, and deciding
one needs domain judgement (is this the same legal person across two registries?).
An annotator without that background cannot apply the rubric, and a gold set built
that way measures the matcher against itself. GLEIF, on the other hand, *states*
that an alias names the same entity - `PREVIOUS_LEGAL_NAME`,
`ALTERNATIVE_LANGUAGE_LEGAL_NAME`, `TRADING_OR_OPERATING_NAME`. Those statements are
ground truth by construction: nobody, human or model, has to judge them.

What that buys and what it costs, stated up front because the chapter must say it:

  buys   a real gold set (147 positives), no annotator, reproducible offline,
         and a per-script breakdown - the Cyrillic half is where name matching
         actually fails, and it is 126 of the 147
  costs  it measures *alias resolution*, not *cross-source alignment*. A number
         from here cannot be quoted as "our entity resolution is 92% accurate
         across sources", because no such number is measurable on this data.

Negatives are pairs of different registrations. Half are hard (they share a
token, so a token matcher fires), half are random, because a negative set made
only of obviously different names flatters every matcher.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import extract
from .lei import normalize_name, normalize_v2, normalize_v3

ROOT = Path(__file__).resolve().parent.parent
CYRILLIC = re.compile(r"[\u0400-\u04FF]")
CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
TOKEN = re.compile(r"[0-9a-z\u0400-\u04ff\u4e00-\u9fff]+")


def script_of(text: str) -> str:
    if CYRILLIC.search(text):
        return "cyrillic"
    if CJK.search(text):
        return "cjk"
    return "latin"


# v2 keeps every script and folds accents. v1 (used by the batch-0 baseline) turns
# any Cyrillic name into the empty string, so a token arm built on it cannot see
# 126 of the 147 hard positives at all - the arm would report a bug, not a result.
def norm(text: str) -> str:
    return normalize_v2(text)


def tokens_v3(text: str) -> set[str]:
    return set(TOKEN.findall(normalize_v3(text)))


def tokens(text: str) -> set[str]:
    return set(TOKEN.findall(norm(text)))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a.intersection(b)) / len(a.union(b))


# --- arms: each is a decision rule over (left, right) -------------------------
ARMS = {
    "exact_v1": lambda a, b: normalize_name(a) == normalize_name(b),
    "exact": lambda a, b: norm(a) == norm(b),
    "jaccard_0.9": lambda a, b: jaccard(tokens(a), tokens(b)) >= 0.9,
    "jaccard_0.7": lambda a, b: jaccard(tokens(a), tokens(b)) >= 0.7,
    "jaccard_0.5": lambda a, b: jaccard(tokens(a), tokens(b)) >= 0.5,
    "exact_v3": lambda a, b: normalize_v3(a) == normalize_v3(b),
    "jaccard_0.5_v3": lambda a, b: jaccard(tokens_v3(a), tokens_v3(b)) >= 0.5,
}


def build_positives(records: list[dict]) -> list[dict]:
    out = []
    for r in records:
        for n in r.get("otherNames") or []:
            if n["name"] == r["legalName"]:
                continue  # byte-identical is not a matching problem
            # Pairs that normalise to the same string are kept on purpose: they are
            # the easy positives, and dropping them would make every arm's recall
            # look catastrophic while hiding that a plain string comparison already
            # recovers a third of the registry's own aliases.
            out.append(
                {
                    "left": r["legalName"],
                    "right": n["name"],
                    "lei": r["lei"],
                    "aliasType": n["type"],
                    "script": script_of(r["legalName"] + " " + n["name"]),
                    "country": (r.get("legalAddress") or {}).get("country"),
                    "label": "SAME",
                }
            )
    return out


def build_negatives(records: list[dict], *, seed: int = 20261212, hard: int = 150, easy: int = 150) -> list[dict]:
    """Different registration number and different LEI means different entity,
    unless a successor relation says otherwise (there are none in this slice)."""
    regd = [r for r in records if r.get("registeredAs")]
    rng = random.Random(seed)
    hard_pool, easy_pool = [], []
    for i, a in enumerate(regd):
        ta = tokens(a["legalName"])
        for b in regd[i + 1 :]:
            if a.get("registeredAs") == b.get("registeredAs"):
                continue
            tb = tokens(b["legalName"])
            shared = ta.intersection(tb)
            pair = {
                "left": a["legalName"],
                "right": b["legalName"],
                "lei_left": a["lei"],
                "lei_right": b["lei"],
                "script": script_of(a["legalName"] + " " + b["legalName"]),
                "shared_tokens": sorted(shared),
                "label": "DIFFERENT",
            }
            if shared:
                hard_pool.append(pair)
            else:
                easy_pool.append(pair)
    rng.shuffle(hard_pool)
    rng.shuffle(easy_pool)
    return hard_pool[:hard] + easy_pool[:easy]


def score(pairs: list[dict], arm) -> dict:
    tp = fp = fn = tn = 0
    per_script = defaultdict(lambda: {"pos": 0, "hit": 0})
    per_type = defaultdict(lambda: {"pos": 0, "hit": 0})
    misses = []
    false_pos = []
    for p in pairs:
        hit = bool(arm(p["left"], p["right"]))
        if p["label"] == "SAME":
            per_script[p["script"]]["pos"] += 1
            per_type[p.get("aliasType", "?")]["pos"] += 1
            if hit:
                per_type[p.get("aliasType", "?")]["hit"] += 1
            if hit:
                tp += 1
                per_script[p["script"]]["hit"] += 1
            else:
                fn += 1
                misses.append(p)
        else:
            if hit:
                fp += 1
                false_pos.append(p)
            else:
                tn += 1
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (2 * precision * recall / (precision + recall)) if precision and recall else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": None if precision is None else round(precision, 4),
        "recall": None if recall is None else round(recall, 4),
        "f1": round(f1, 4),
        "false_positive_rate": round(fp / (fp + tn), 4) if fp + tn else None,
        "recall_by_script": {
            k: round(v["hit"] / v["pos"], 4) for k, v in sorted(per_script.items()) if v["pos"]
        },
        "positives_by_script": {k: v["pos"] for k, v in sorted(per_script.items())},
        "recall_by_alias_type": {
            k: round(v["hit"] / v["pos"], 4) for k, v in sorted(per_type.items()) if v["pos"]
        },
        "hits_by_alias_type": {k: f"{v['hit']}/{v['pos']}" for k, v in sorted(per_type.items()) if v["pos"]},
        "misses": [{"left": m["left"][:60], "right": m["right"][:60], "script": m["script"]} for m in misses[:8]],
        "false_positives": [
            {
                "left": f["left"][:60],
                "right": f["right"][:60],
                "shared_tokens": f.get("shared_tokens", []),
            }
            for f in false_pos[:8]
        ],
    }


def run(out: Path, *, seed: int = 20261212) -> dict:
    recs = extract.load_lease()
    pos = build_positives(recs)
    neg = build_negatives(recs, seed=seed)
    pairs = pos + neg
    result = {
        "gold": {
            "positives": len(pos),
            "negatives": len(neg),
            "negatives_hard": sum(1 for n in neg if n.get("shared_tokens")),
            "positives_by_alias_type": dict(Counter(p["aliasType"] for p in pos)),
            "positives_by_script": dict(Counter(p["script"] for p in pos)),
            "source": "GLEIF otherNames: the registry states these names denote the same entity",
            "normaliser": "exact_v1 is the batch-0 baseline (drops Cyrillic, splits accented Latin); the rest use v2",
        },
        "negative_policy": "different registeredAs and different LEI; half share at least one token",
        "arms": {},
    }
    for name, arm in ARMS.items():
        result["arms"][name] = score(pairs, arm)

    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Chapter 8 · 别名解析（登记机构自述真值）",
        "",
        f"正例 {len(pos)}（别名 ↔ 法定名，登记机构声明同一实体），"
        f"负例 {len(neg)}（不同注册号 + 不同 LEI，其中 {result['gold']['negatives_hard']} 对共享至少一个词）",
        "",
        "| 判据 | 精确率 | 召回 | F1 | 误报率 | 拉丁召回 | 西里尔召回 | 中文召回 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, m in result["arms"].items():
        rs = m["recall_by_script"]
        fmt = lambda v: "n/a" if v is None else f"{v:.3f}"  # noqa: E731
        lines.append(
            f"| `{name}` | {fmt(m['precision'])} | {fmt(m['recall'])} | {m['f1']:.3f} | "
            f"{fmt(m['false_positive_rate'])} | {fmt(rs.get('latin'))} | "
            f"{fmt(rs.get('cyrillic'))} | {fmt(rs.get('cjk'))} |"
        )
    lines += [
        "",
        "**这一节测的是别名解析，不是跨源对齐。** OFAC 没有 LEI 也没有注册号，"
        "跨源那一半在这份数据上无法机械获得真值，因此未测量——不是通过，是没做。",
        "",
        "正例按别名类型：" + json.dumps(result["gold"]["positives_by_alias_type"], ensure_ascii=False),
        "",
        "各判据按别名类型的命中/正例：",
        "",
    ]
    for name, m in result["arms"].items():
        hits = m.get("hits_by_alias_type", {})
        lines.append(f"- `{name}`: " + ", ".join(f"{k} {v}" for k, v in hits.items()))
    lines += [
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "8-entity-resolution")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    r = run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
