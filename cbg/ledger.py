#!/usr/bin/env python3
"""Chapter 15's ledger: the numbers you take into a budget meeting, and their labels.

A one-off benchmark answers "how fast is it". A ledger answers "what does a thousand
documents cost me, this month, and which line moved". The difference is that every line
carries three things: a number, the definition it was computed under, and a label saying
whether it is measured here, projected from a measurement, or simply declared because this
repository cannot measure it.

That third label is the whole point. A ledger whose every row looks equally solid is a
ledger nobody can audit, and the rows that get argued about in a budget meeting are exactly
the ones that were projected without saying so.

Lines in this ledger:

  validation latency   per-record p50/p95/p99 over 400 records, measured
  throughput           records per second, single process, measured
  validation per 1k    derived from the above (multiplication, not a new measurement)
  extraction per 1k    the rule-based stub from chapter 11, measured; the model path is
                       declared, because this repository has no model client
  graph query p95      chapter 9's traversal queries, repeated, measured
  review load          flagged records per 1,000, measured; expert hours, declared
  storage per record   records + violations + spans, measured

Run: `python3 -m cbg.ledger --out runs/15-ledger`
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from . import extract as source
from . import schema
from .extraction import extract_labelled_spans, render_labelled
from .graph_query import build, q3, q4

ROOT = Path(__file__).resolve().parent.parent


def percentiles(samples: list[float]) -> dict:
    ordered = sorted(samples)
    def pct(p: float) -> float:
        idx = min(len(ordered) - 1, int(round(p / 100 * (len(ordered) - 1))))
        return ordered[idx]
    return {
        "n": len(ordered),
        "p50_us": round(pct(50) * 1e6, 3),
        "p95_us": round(pct(95) * 1e6, 3),
        "p99_us": round(pct(99) * 1e6, 3),
        "max_us": round(ordered[-1] * 1e6, 3),
    }


def validation_latency(records: list[dict], repeats: int = 200) -> dict:
    per_record: list[float] = []
    batch_times: list[float] = []
    for _ in range(repeats):
        started = time.perf_counter()
        for r in records:
            t0 = time.perf_counter()
            schema.check(r)
            per_record.append(time.perf_counter() - t0)
        batch_times.append(time.perf_counter() - started)
    best_batch = min(batch_times)
    stats = percentiles(per_record)
    stats["throughput_records_per_s"] = round(len(records) / best_batch, 1)
    stats["batch_best_ms"] = round(best_batch * 1000, 3)
    # Multiplication of a measurement, not a new measurement - labelled as derived.
    stats["per_1000_docs_ms"] = round(best_batch * 1000 / len(records) * 1000, 2)
    return stats


def extraction_latency(records: list[dict], repeats: int = 20) -> dict:
    samples: list[float] = []
    for _ in range(repeats):
        started = time.perf_counter()
        for r in records:
            extract_labelled_spans(render_labelled(r))
        samples.append(time.perf_counter() - started)
    best = min(samples)
    return {
        "batch_best_ms": round(best * 1000, 3),
        "per_1000_docs_ms": round(best * 1000 / len(records) * 1000, 2),
        "records_per_s": round(len(records) / best, 1),
    }


def graph_latency(records: list[dict], listings: list[dict], repeats: int = 20) -> dict:
    ctx = build(records, listings)
    out = {}
    for name, fn in (("q3_three_hops", q3), ("q4_aggregation", q4)):
        samples = []
        for _ in range(repeats):
            for mode in ("graph_walk",):
                t0 = time.perf_counter()
                fn(ctx, mode)
                samples.append(time.perf_counter() - t0)
        out[name] = percentiles(samples)
    return out


def review_load(records: list[dict], faults: list[dict]) -> dict:
    flagged = sum(1 for r in records if schema.check(r))
    return {
        "records": len(records),
        "flagged": flagged,
        "flagged_per_1000": round(flagged / len(records) * 1000, 1),
        "faults": len(faults),
        "expert_hours": None,
        "expert_hours_note": "declared, not measured: no time log exists in this repository",
    }


def storage(records: list[dict]) -> dict:
    records_bytes = len(json.dumps(records, ensure_ascii=False).encode())
    violations = [
        {"lei": r.get("lei"), "violations": [v.__dict__ for v in schema.check(r)]}
        for r in records
        if schema.check(r)
    ]
    violations_bytes = len(json.dumps(violations, ensure_ascii=False).encode())
    spans_bytes = sum(
        len(json.dumps(extract_labelled_spans(render_labelled(r)), separators=(",", ":")).encode())
        for r in records
    )
    total = records_bytes + violations_bytes + spans_bytes
    return {
        "records_bytes": records_bytes,
        "violations_bytes": violations_bytes,
        "spans_bytes": spans_bytes,
        "total_bytes": total,
        "bytes_per_record": round(total / len(records), 1),
    }


def run(out: Path) -> dict:
    records = source.load_lease()
    listings = source.load_listings()
    from .experiments import build_faults

    ledger = {
        "validation": validation_latency(records),
        "extraction_stub": extraction_latency(records),
        "graph": graph_latency(records, listings),
        "review": review_load(records, build_faults(records)),
        "storage": storage(records),
        "declared_not_measured": [
            "model tokens and their price (no model client in this repository)",
            "expert review hours (no time log)",
            "network and end-to-end request latency in the caller's system",
        ],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "ledger.md").write_text(render(ledger), encoding="utf-8")
    return ledger


def render(l: dict) -> str:
    v, e, g, r, s = l["validation"], l["extraction_stub"], l["graph"], l["review"], l["storage"]
    lines = [
        "# 第 15 章 · 成本与延迟账（本仓库的第一版）",
        "",
        "每一行都带口径与标签：**实测** = 本仓库跑出来；**推算** = 由实测乘出来；"
        "**声明** = 本仓库无法测，只写明为什么。",
        "",
        "| 行 | 数值 | 口径 | 标签 |",
        "|---|---|---|---|",
        f"| 校验 p50 | {v['p50_us']} µs/条 | 400 条 × 200 轮，逐条计时 | 实测 |",
        f"| 校验 p95 | {v['p95_us']} µs/条 | 同上 | 实测 |",
        f"| 校验 p99 | {v['p99_us']} µs/条 | 同上 | 实测 |",
        f"| 吞吐 | {v['throughput_records_per_s']} 条/秒 | 单进程，最优轮 | 实测 |",
        f"| 校验 / 千条 | {v['per_1000_docs_ms']} ms | 由吞吐乘算 | 推算 |",
        f"| 抽取（规则桩）/ 千条 | {e['per_1000_docs_ms']} ms | 带标签格式，含 span | 实测 |",
        f"| 图查询三跳 p95 | {g['q3_three_hops']['p95_us']} µs/次 | 邻接遍历，20 轮 | 实测 |",
        f"| 图查询聚合 p95 | {g['q4_aggregation']['p95_us']} µs/次 | 同上 | 实测 |",
        f"| 每千条待复核 | {r['flagged_per_1000']} 条 | 触发任一约束 | 实测 |",
        f"| 专家复核工时 | — | 无工时记录 | 声明 |",
        f"| 模型 token 与价格 | — | 无模型客户端 | 声明 |",
        f"| 存储 / 条 | {s['bytes_per_record']} B | 记录 + 违规 + span | 实测 |",
        "",
        "## 未测项",
        "",
    ]
    for d in l["declared_not_measured"]:
        lines.append(f"- {d}")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "15-ledger")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "ledger.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
