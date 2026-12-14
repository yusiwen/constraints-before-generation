#!/usr/bin/env python3
"""Chapter 5's measurement: what an ontology actually costs, and what the cheap
substitutes miss.

The chapter's claim is that bootstrapping costs expert hours rather than annotation
hours, and that the steady-state bill is ownership and change process. Only part of
that can be measured from a repository. So this script splits the cost table into two
halves and never mixes them:

  measured   code size by concern, runtime per record, storage ratio, the reference
             surface of each constraint, and what the three lightweight substitutes
             actually catch
  declared   expert hours and coordination cost - stated as estimates, in the
             chapter, with the reason they are not measured here

The substitutes are not strawmen: each is measured by running it.

  db_only      only the constraints a database CHECK could express (single field,
               no computation beyond a set membership): C1 is a checksum and does
               not qualify; C2 and C3 do. This is what "we already have constraints
               in the database" buys.
  json_schema  structurally the same ceiling as db_only: shape and membership, no
               cross-field, no temporal. Reported separately because it is the
               substitute teams actually reach for, and it costs the same nothing.
  sampled      review every 20th record by hand (5%). Measured by doing exactly that
               and comparing what the sample sees with what the full pass sees.

Run: `python3 -m cbg.cost --out runs/5-cost`
"""

from __future__ import annotations

import argparse
import inspect
import json
import re
import sys
import time
from pathlib import Path

from . import extract as source
from . import schema
from .experiments import build_faults

ROOT = Path(__file__).resolve().parent.parent

# Which concern each module pays for. The point of the split is the ratio between
# the declarations (schema) and everything built around them.
CONCERN = {
    "schema": "declarations",
    "validate": "policy",
    "extract": "plumbing",
    "store": "plumbing",
    "pipeline": "plumbing",
    "run": "plumbing",
    "lei": "plumbing",
    "experiments": "evaluation",
    "entity_eval": "evaluation",
    "minimal": "evaluation",
    "extraction": "evaluation",
    "degradation": "evaluation",
    "attribution": "evaluation",
    "antipatterns": "evaluation",
    "__init__": "plumbing",
}

# A database CHECK can test membership against a set and compare two columns in the
# same row. It cannot run a modulus over a string, so C1 is out on purpose.
DB_EXPRESSIBLE = ("C2", "C3")


def code_size() -> dict:
    by_concern: dict[str, int] = {}
    by_module: dict[str, int] = {}
    for path in sorted((ROOT / "cbg").glob("*.py")):
        lines = len(path.read_text(encoding="utf-8").splitlines())
        by_module[path.stem] = lines
        by_concern[CONCERN.get(path.stem, "plumbing")] = by_concern.get(CONCERN.get(path.stem, "plumbing"), 0) + lines
    total = sum(by_module.values())
    declaration_lines = sum(len(inspect.getsource(c.check).splitlines()) for c in schema.CONSTRAINTS)
    return {
        "by_module": by_module,
        "by_concern": by_concern,
        "total_lines": total,
        "constraint_function_lines": declaration_lines,
        "declaration_share": round(declaration_lines / total, 4),
        "evaluation_share": round(by_concern.get("evaluation", 0) / total, 4),
    }


def reference_surface() -> dict:
    """How many places mention each constraint id: the tax on changing one."""
    out = {}
    search_roots = [ROOT / "cbg", ROOT / "scripts", ROOT / "src" / "zh"]
    for c in schema.CONSTRAINTS:
        files = 0
        lines = 0
        for root in search_roots:
            for path in root.rglob("*"):
                if path.suffix not in (".py", ".md") or not path.is_file():
                    continue
                try:
                    text = path.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                hits = len(re.findall(rf"\b{c.id}\b", text))
                if hits:
                    files += 1
                    lines += hits
        out[c.id] = {"files": files, "mentions": lines, "definition_lines": len(inspect.getsource(c.check).splitlines())}
    return out


def runtime(records: list[dict]) -> dict:
    def best(subset: list[dict], repeats: int = 20) -> float:
        fastest = float("inf")
        for _ in range(repeats):
            t0 = time.perf_counter()
            for r in subset:
                schema.check(r)
            fastest = min(fastest, time.perf_counter() - t0)
        return fastest

    full = best(records)
    out = {"ms_total_400": round(full * 1000, 3), "us_per_record": round(full / len(records) * 1e6, 2)}
    # Scaling: the same check over 1/4, 1/2 and the whole set. Linear means the cost
    # is per record, not per batch, which is what makes the numbers extrapolatable.
    for n in (100, 200, 400):
        ms = round(best(records[:n]) * 1000, 3)
        out[f"ms_at_{n}"] = ms
    out["projected_ms_per_100k"] = round(out["us_per_record"] * 100_000 / 1000, 1)
    return out


def storage() -> dict:
    data_bytes = sum(p.stat().st_size for p in (ROOT / "data" / "case").glob("*") if p.suffix in (".jsonl", ".csv"))
    schema_bytes = (ROOT / "cbg" / "schema.py").stat().st_size
    return {
        "ontology_bytes": schema_bytes,
        "data_bytes": data_bytes,
        "ratio": f"1:{round(data_bytes / schema_bytes)}",
    }


def substitutes(records: list[dict], faults: list[dict]) -> dict:
    real_violations_all = sum(len(schema.check(r)) for r in records)
    out = {}

    for name, only in (("db_only", DB_EXPRESSIBLE), ("json_schema", DB_EXPRESSIBLE)):
        caught = sum(1 for f in faults if schema.check(f["record"], only=only))
        real = sum(1 for r in records if schema.check(r, only=only))
        out[name] = {
            "constraints": list(only),
            "faults_caught_of_40": caught,
            "real_records_flagged": real,
            "lost_fault_kinds": sorted({f["kind"] for f in faults if not schema.check(f["record"], only=only)}),
        }

    # 5% sample review: every 20th record. What a hand review of a sample would see.
    sample = records[::20]
    sample_violations = sum(1 for r in sample if schema.check(r))
    full_violations = sum(1 for r in records if schema.check(r))
    out["sampled_5pct"] = {
        "records_reviewed": len(sample),
        "records_with_violation_found": sample_violations,
        "records_with_violation_total": full_violations,
        "share_found": round(sample_violations / full_violations, 3) if full_violations else None,
        "violations_found": sum(len(schema.check(r)) for r in sample),
        "violations_total": real_violations_all,
    }
    return out


def run(out: Path) -> dict:
    records = source.load_lease()
    faults = build_faults(records)
    result = {
        "records": len(records),
        "code": code_size(),
        "reference_surface": reference_surface(),
        "runtime": runtime(records),
        "storage": storage(),
        "substitutes": substitutes(records, faults),
        "declared_not_measured": [
            "expert hours to author the ontology (no time log exists in this repository)",
            "coordination cost per change (no issue history: the repository has no tracker)",
            "annotation hours (the annotation round was prepared and never run - see annotation/README.md)",
        ],
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    c, rt, st, sub, ref = r["code"], r["runtime"], r["storage"], r["substitutes"], r["reference_surface"]
    lines = [
        "# 第 5 章 · 本体的成本结构",
        "",
        f"{r['records']} 条真实记录，40 条注入故障。左半是可测的，右半是声明为未测的。",
        "",
        "## 可测的一半",
        "",
        "| 项 | 数值 |",
        "|---|---|",
        f"| 约束函数总行数 | {c['constraint_function_lines']} 行 |",
        f"| 仓库代码总行数（cbg/） | {c['total_lines']} 行 |",
        f"| 声明占比 | {c['declaration_share']:.1%} |",
        f"| 评估代码占比 | {c['evaluation_share']:.1%} |",
        f"| 跑一遍 400 条 | {rt['ms_total_400']} ms（{rt['us_per_record']} µs/条） |",
        f"| 外推 10 万条 | {rt['projected_ms_per_100k']} ms |",
        f"| 本体字节 : 数据字节 | {st['ratio']}（{st['ontology_bytes']} B : {st['data_bytes']} B） |",
        "",
        "### 变更一个约束要碰多少地方",
        "",
        "| 约束 | 定义行数 | 被引用文件数 | 被引用次数 | 引用/定义 |",
        "|---|---|---|---|---|",
    ]
    for cid, v in ref.items():
        lines.append(
            f"| {cid} | {v['definition_lines']} | {v['files']} | {v['mentions']} | "
            f"{round(v['mentions'] / v['definition_lines'], 1)}× |"
        )
    lines += [
        "",
        "## 三种轻量替代，各自的上限",
        "",
        "| 替代 | 能表达 | 抓到 40 条里的 | 真实数据标记 | 丢掉哪几类 |",
        "|---|---|---|---|---|",
    ]
    for name in ("db_only", "json_schema"):
        s = sub[name]
        lines.append(
            f"| {name} | {', '.join(s['constraints'])} | {s['faults_caught_of_40']} | {s['real_records_flagged']} | "
            f"{', '.join(s['lost_fault_kinds']) or '—'} |"
        )
    sp = sub["sampled_5pct"]
    lines.append(
        f"| sampled_5pct | 人工看 {sp['records_reviewed']} 条 | — | 发现 {sp['records_with_violation_found']}/{sp['records_with_violation_total']} 条"
        f"（{sp['share_found']:.1%}） | 抽样看不到的部分 |"
    )
    lines += ["", "## 声明为未测的部分", ""]
    for d in r["declared_not_measured"]:
        lines.append(f"- {d}")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "5-cost")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
