#!/usr/bin/env python3
"""Chapter 17's measurement: attributing failures to data, ontology, implementation, model.

"Prove the output is controlled" needs an attribution taxonomy, not a score. A
single accuracy number tells you the system is imperfect; attribution tells you
what to fix. The four categories, in the order they must be tried:

  data           the source is like this and the system handled it correctly
  ontology       the contract is missing a distinction the case needs
  implementation the contract exists and the code does not honour it
  model          the model produced something the contract cannot constrain

Order matters. Attribution drifts to "the model got it wrong" because that is the
cheapest explanation to accept and the slowest to disprove, so the rubric runs the
cheap checks first: is the input like this (data), does the contract cover it
(ontology), does the code follow the contract (implementation), and only then is
the model a candidate.

This round has a specific finding worth stating before the numbers: there is no
model in this build, so model-attributed failures must come out at zero. That zero
is a gap in the apparatus, not a verdict on models - the same rubric applied to a
pipeline with an LLM stage is where the fourth category earns its place.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The rubric, applied by rule rather than per sample. Every class in the bad-sample
# set maps to exactly one attribution, and the map is asserted to be total, so a
# new class cannot quietly default to "model".
CLASS_TO_ATTRIBUTION = {
    "real_data_defect": "data",
    "cross_source_match": "ontology",
    "level_confusion": "ontology",
    "constraint_coverage": "ontology",
    "baseline_bug": "implementation",
}

ATTRIBUTION_ORDER = ("data", "ontology", "implementation", "model")

RUBRIC = {
    "data": "the record is like this in the source; handling it as an error would "
    "damage legal records. The system was right or the data cannot be right.",
    "ontology": "the contract does not represent a distinction the case needs "
    "(alias kind, fund level, name period, verification level).",
    "implementation": "the contract is right and the code does not honour it: "
    "normaliser, checksum, cardinality, flag handling.",
    "model": "an LLM stage produced an output the contract cannot constrain or "
    "verify. Requires a measured model stage to attribute anything here.",
}

# The four metrics the chapter's report has to carry, with their denominators
# written out - a metric without a denominator is a rumour.
METRIC_DEFINITIONS = {
    "violation_rate": "violations / records, split by severity. Refusals are a "
    "different number and must never be merged into it.",
    "extraction_accuracy": "correct fields / extracted fields, against a labelled "
    "sample. Not measured this round: there is no model stage, and counting "
    "structural JSON parsing as extraction would inflate it.",
    "alignment_accuracy": "precision/recall on a stated gold set. Measured on 239 "
    "registry-stated alias pairs; cross-source alignment is not measurable here.",
    "refusal_rate": "refusals / requests, always paired with 'should have refused "
    "but did not', because either number alone can be gamed.",
}


def load_samples() -> list[dict]:
    path = ROOT / "bad_samples" / "samples.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    unknown = sorted({r["class"] for r in rows} - set(CLASS_TO_ATTRIBUTION))
    if unknown:
        raise SystemExit(
            f"classes with no attribution: {unknown}. Add them to the rubric; do not "
            "let a new class default to a category."
        )
    for r in rows:
        r["attribution"] = CLASS_TO_ATTRIBUTION[r["class"]]
    return rows


def chapter_spread(samples: list[dict]) -> dict:
    """Which chapters each attribution touches. A failure that touches six chapters
    is not a bug, it is a missing distinction - that is the signal this table reads."""
    out: dict[str, Counter] = defaultdict(Counter)
    for s in samples:
        for ch in s.get("chapters", []):
            out[s["attribution"]][ch] += 1
    return {k: dict(sorted(v.items())) for k, v in sorted(out.items())}


def run(out: Path) -> dict:
    samples = load_samples()
    counts = Counter(s["attribution"] for s in samples)
    result = {
        "samples": len(samples),
        "by_attribution": {k: counts.get(k, 0) for k in ATTRIBUTION_ORDER},
        "by_class": dict(sorted(Counter(s["class"] for s in samples).items())),
        "chapter_spread": chapter_spread(samples),
        "rubric": RUBRIC,
        "metric_definitions": METRIC_DEFINITIONS,
        "model_stage_present": False,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Chapter 17 · 失败归因",
        "",
        f"样本 {result['samples']} 条，按归因分布："
        + "、".join(f"{k} {v}" for k, v in result["by_attribution"].items()),
        "",
        "| 归因 | 条数 | 判定依据 |",
        "|---|---|---|",
    ]
    for k in ATTRIBUTION_ORDER:
        lines.append(f"| `{k}` | {result['by_attribution'][k]} | {RUBRIC[k]} |")
    lines += [
        "",
        "## 按章节分布",
        "",
        "| 归因 | 触及的章 |",
        "|---|---|",
    ]
    for k, spread in result["chapter_spread"].items():
        lines.append(f"| `{k}` | " + "、".join(f"{ch}:{n}" for ch, n in spread.items()) + " |")
    lines += [
        "",
        "**模型一类为 0，不是结论而是缺口**：本轮装置里没有模型阶段。",
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "17-attribution")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    r = run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
