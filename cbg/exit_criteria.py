#!/usr/bin/env python3
"""Chapter 20: the exit checklist and the transfer checklist, both computed.

The chapter's thesis is that the criteria from chapter 4 can be run backwards. Chapter 4
asked "should you build one"; this asks "what would make you stop", and it only counts if
the triggers are numbers that exist rather than sentiments that sound prudent.

Two outputs.

EXIT. Six signals, each read from an artefact this repository already committed, each with a
threshold. Every threshold is a **judgement value**, labelled as such - the point of the
checklist is not that the numbers are right, it is that the numbers exist and that changing
them changes the verdict at a place you can point to. So the module also sweeps each
threshold and reports where the verdict flips: a trigger that never flips is decoration.

TRANSFER. "Does this carry to another domain" is answerable by counting: which modules name
LEI, OFAC, GLEIF or a jurisdiction field, and which do not. The generic ones - the validator
shape, the ledger, the linter, the graph-query comparison - carry. The domain ones do not,
and pretending otherwise is how a method gets sold as a product.

Run: `python3 -m cbg.exit_criteria --out runs/20-exit`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DOMAIN_TOKENS = (
    "lei",
    "ofac",
    "gleif",
    "sdn",
    "jurisdiction",
    "legalName",
    "nextRenewalDate",
    "registeredAs",
    "alt.csv",
)

# Each signal: where it comes from, what it means, and the threshold at which it fires.
# `direction` says which side of the threshold is alarming.
SIGNALS = {
    "silent_without_ontology": {
        "value_from": "runs/12-degradation: accept/accept on faults, silent / records",
        "means": "share of wrong records that pass silently when nothing checks them; "
        "1.0 means every defect gets through, which is the case for an ontology",
        "threshold": 0.10,
        "direction": "below_fires",
        "fires_when": "an ontology that only removes <10% of silent failures is not paying for itself",
        "label": "judgement value",
    },
    "violation_rate": {
        "value_from": "runs/12-degradation: accept/accept on real, silent+violations / records",
        "means": "share of real records the constraint set touches",
        "threshold": 0.60,
        "direction": "above_fires",
        "fires_when": "above 60% the constraints describe the data, not a defect: shrink the scope",
        "label": "judgement value",
    },
    "review_load_per_1000": {
        "value_from": "runs/15-ledger: flagged / records * 1000",
        "means": "records per thousand that need a person",
        "threshold": 500.0,
        "direction": "above_fires",
        "fires_when": "above 500 the queue is the product's bottleneck, not the model",
        "label": "judgement value",
    },
    "drift_per_day": {
        "value_from": "runs/13-drift: changed records / records (one day apart)",
        "means": "share of records whose content changes per day",
        "threshold": 0.01,
        "direction": "above_fires",
        "fires_when": "above 1%/day no pinned baseline survives a quarter: migrate the source, not the ontology",
        "label": "judgement value",
    },
    "builder_acceptance": {
        "value_from": "runs/7-builder-gate: admitted / candidates",
        "means": "share of model-proposed rules that survive the mechanical gates",
        "threshold": 0.10,
        "direction": "below_fires",
        "fires_when": "below 10% the model stage is not producing rules worth reviewing",
        "label": "judgement value",
    },
    "cost_ms_per_1000": {
        "value_from": "runs/15-ledger: validation per 1000 documents",
        "means": "machine cost of checking a thousand documents",
        "threshold": None,
        "direction": "none",
        "fires_when": "no threshold: recorded so the trend is visible, never a trigger on its own",
        "label": "measured",
    },
}


def load_signals() -> dict:
    deg = json.loads((ROOT / "runs" / "12-degradation" / "metrics.json").read_text(encoding="utf-8"))["grid"]
    accept = next(c for c in deg if c["on_error"] == "accept" and c["on_warn"] == "accept")
    faults, real = accept["faults"], accept["real"]

    ledger = json.loads((ROOT / "runs" / "15-ledger" / "metrics.json").read_text(encoding="utf-8"))
    drift = json.loads((ROOT / "runs" / "13-drift" / "metrics.json").read_text(encoding="utf-8"))["drift"]
    builder = json.loads((ROOT / "runs" / "7-builder-gate" / "metrics.json").read_text(encoding="utf-8"))

    summary = builder.get("summary") or {}
    admitted = summary.get("admitted")
    candidates = summary.get("proposed")

    return {
        "silent_without_ontology": round(faults["silent"] / faults["records"], 4),
        # Violations / records. Silent admissions are counted separately and deliberately
        # not added in: chapter 19's whole point is that the two numbers never merge.
        "violation_rate": round(
            min(1.0, sum(real["violations_by_kind"].values()) / real["records"]), 4
        ),
        "review_load_per_1000": ledger["review"]["flagged_per_1000"],
        "drift_per_day": round(drift["records_with_any_change"] / drift["batch_a"], 4),
        "builder_acceptance": round((admitted or 0) / (candidates or 1), 4),
        "cost_ms_per_1000": ledger["validation"]["per_1000_docs_ms"],
    }


def verdict(values: dict, thresholds: dict) -> list[str]:
    """Declared priority: stop > migrate source > shrink > keep. First match wins."""
    fired = []
    def fires(name: str) -> bool:
        spec = SIGNALS[name]
        t = thresholds.get(name, spec["threshold"])
        if t is None:
            return False
        v = values[name]
        return v < t if spec["direction"] == "below_fires" else v > t

    for name, action in (
        ("silent_without_ontology", "stop: the ontology does not pay for itself"),
        ("drift_per_day", "migrate the data source before touching the ontology"),
        ("violation_rate", "shrink the scope: the constraint describes the data"),
        ("review_load_per_1000", "shrink the scope: the review queue is the bottleneck"),
        ("builder_acceptance", "drop the model stage: keep the mechanical gates"),
    ):
        if fires(name):
            fired.append(f"{name} -> {action}")
    return fired


def sweep(values: dict, name: str, points: list[float]) -> dict:
    """Where the verdict flips, and nothing else claims to know the right threshold."""
    base = SIGNALS[name]
    flips = []
    previous = None
    for p in points:
        v = verdict(values, {name: p})
        state = tuple(v)
        if previous is not None and state != previous:
            flips.append({"threshold": p, "from": list(previous), "to": list(state)})
        previous = state
    return {"signal": name, "points": len(points), "flips": flips, "base_threshold": base["threshold"]}


def domain_density() -> dict:
    """Which modules carry to another domain, counted rather than argued."""
    rows = []
    for path in sorted((ROOT / "cbg").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        lines = [l for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
        lowered = [l.lower() for l in lines]
        hits = 0
        for l in lowered:
            if any(t.lower() in l for t in DOMAIN_TOKENS):
                hits += 1
        rows.append(
            {
                "module": path.name,
                "lines": len(lines),
                "domain_lines": hits,
                "density": round(hits / len(lines), 3) if lines else 0.0,
                # 5% is a judgement value, not a measurement: it separates "this module names
                # the domain because it is about the domain" from "it mentions a field once".
                "carries": "domain-bound" if lines and hits / len(lines) > 0.05 else "generic",
            }
        )
    total = 0
    domain = 0
    generic_lines = 0
    for r in rows:
        total += int(r["lines"])
        domain += int(r["domain_lines"])
        if r["carries"] == "generic":
            generic_lines += int(r["lines"])
    return {
        "modules": rows,
        "total_lines": total,
        "domain_lines": domain,
        "generic_lines": generic_lines,
        "generic_share": round(generic_lines / total, 3) if total else 0.0,
    }


def run(out: Path) -> dict:
    values = load_signals()
    fired = verdict(values, {})
    sweeps = [
        sweep(values, "violation_rate", [round(0.30 + i * 0.05, 2) for i in range(13)]),
        sweep(values, "review_load_per_1000", [float(200 + i * 50) for i in range(13)]),
        sweep(values, "drift_per_day", [round(0.001 * i, 3) for i in range(1, 21)]),
        sweep(values, "builder_acceptance", [round(0.02 * i, 2) for i in range(1, 21)]),
    ]
    result = {
        "signals": {
            name: {
                "value": values[name],
                "threshold": SIGNALS[name]["threshold"],
                "direction": SIGNALS[name]["direction"],
                "label": SIGNALS[name]["label"],
                "means": SIGNALS[name]["means"],
                "fires_when": SIGNALS[name]["fires_when"],
                "value_from": SIGNALS[name]["value_from"],
            }
            for name in SIGNALS
        },
        "verdict": fired or ["keep: no exit trigger is met at the declared thresholds"],
        "sweeps": sweeps,
        "transfer": domain_density(),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    lines = ["# 第 20 章 · 退出清单与迁移清单（本仓库实测）", "", "## 六个信号", "",
             "| 信号 | 值 | 阈值 | 方向 | 标签 |", "|---|---|---|---|---|"]
    for name, s in r["signals"].items():
        t = "—" if s["threshold"] is None else s["threshold"]
        lines.append(f"| `{name}` | {s['value']} | {t} | {s['direction']} | {s['label']} |")
    lines += ["", "## 判定", ""]
    for v in r["verdict"]:
        lines.append(f"- {v}")
    lines += ["", "## 阈值挪到哪里结论会翻", "", "| 信号 | 翻转点 | 从 | 到 |", "|---|---|---|---|"]
    for s in r["sweeps"]:
        if not s["flips"]:
            lines.append(f"| `{s['signal']}` | 无翻转 | — | — |")
            continue
        for f in s["flips"]:
            lines.append(f"| `{s['signal']}` | {f['threshold']} | {'; '.join(f['from']) or 'ok'} | {'; '.join(f['to']) or 'ok'} |")
    t = r["transfer"]
    lines += [
        "",
        "## 迁移清单：哪些带着走",
        "",
        f"{t['total_lines']} 行代码里，{t['domain_lines']} 行提到本领域字段，"
        f"{t['generic_lines']} 行（{t['generic_share'] * 100:.1f}%）与本领域无关。",
        "",
        "| 模块 | 行数 | 领域行 | 判定 |",
        "|---|---|---|---|",
    ]
    for m in t["modules"]:
        lines.append(f"| `{m['module']}` | {m['lines']} | {m['domain_lines']} | {m['carries']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "20-exit")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
