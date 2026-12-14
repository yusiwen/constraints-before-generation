#!/usr/bin/env python3
"""Appendix C: the evaluation and attribution tables, as templates plus a linter.

A template that is only a table header is advice. A template with a linter is a rule: the
columns are what you must fill, and the checks are what the numbers must satisfy before
anyone is allowed to read them. Both templates here come from tables this book actually
filled (chapters 12 and 17), so the columns are known to be sufficient rather than
plausible.

The linter enforces four things, each of which corresponds to a published mistake:

  sum           admitted + uncertain + refused + dropped == records
                (a row whose counts do not add up is a row somebody edited by hand)
  rate          every percentage equals its own counts, within half a point
                (43% against 172/400 is an arithmetic slip that reads as a finding)
  denominator   every row states the population it is a rate of
                (the book's "two denominators" problem: 40 injected faults and 400 real
                records are not poolable, and pooling them is how a chapter reports 91%)
  evidence      every attribution row carries the artefact that justifies it
                (attribution without evidence is a guess with a column header)

Run: `python3 -m cbg.evallint --out runs/C-eval-templates`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EVAL_COLUMNS = [
    ("arm", "the one thing that differs from the other rows"),
    ("denominator", "the population this row is a rate of; write the noun, not just the number"),
    ("records", "how many rows entered the pipeline in this arm"),
    ("admitted", "passed with no violation"),
    ("uncertain", "passed but flagged"),
    ("refused", "blocked"),
    ("dropped", "removed before judgement"),
    ("silent", "wrong and admitted; the number the whole book is about"),
    ("rate", "silent / denominator, as a percentage"),
]

ATTR_COLUMNS = [
    ("sample", "stable identifier of the bad sample"),
    ("class", "what kind of failure it is"),
    ("attribution", "data | ontology | implementation | model"),
    ("evidence", "the artefact that shows it: file, field, run path"),
    ("fixed_by", "which change would have prevented it"),
]

DEF_COLUMNS = [
    ("metric", "the name used in every other table"),
    ("definition", "what it is a ratio of, written out"),
    ("denominator", "the population, as a noun and a number"),
    ("label", "measured | derived | declared"),
    ("source", "the artefact under runs/, or why it is declared"),
]

MATRIX_COLUMNS = [
    ("on_error", "policy for error-level violations: refuse | drop | mark_uncertain | accept"),
    ("on_warn", "policy for warning-level violations"),
    ("faults_silent", "wrong and admitted on the 40 injected faults"),
    ("real_silent", "wrong and admitted on the 400 real records"),
    ("note", "what this cell buys and what it costs"),
]

TEMPLATES = {
    "eval-table.md": """# Evaluation table

One row per arm. The rule that matters: **every rate names its denominator**, and the
denominators of different arms are never pooled unless a row says so explicitly.

| {" | ".join(c for c, _ in EVAL_COLUMNS)} |
|{"|".join("---" for _ in EVAL_COLUMNS)}|
""" + "\n".join(f"|  |  |  |  |  |  |  |  |  |  |" for _ in range(2)) + """

Column meanings:

""" + "\n".join(f"- `{c}`: {d}" for c, d in EVAL_COLUMNS) + """
""",
    "definitions-table.md": """# Definitions table

Every other table's numbers are only comparable if these rows exist. A metric with no
denominator is a rumour; a metric with no label cannot be audited.

| {" | ".join(c for c, _ in DEF_COLUMNS)} |
|{"|".join("---" for _ in DEF_COLUMNS)}|
|  |  |  |  |  |

Column meanings:

""" + "\n".join(f"- `{c}`: {d}" for c, d in DEF_COLUMNS) + """
""",
    "degradation-matrix.md": """# Degradation matrix

The grid that answers "what happens when a violation is found" - one row per policy pair,
two populations side by side, because a single silent count over both is how a chapter
reports 91% and means nothing.

| {" | ".join(c for c, _ in MATRIX_COLUMNS)} |
|{"|".join("---" for _ in MATRIX_COLUMNS)}|
|  |  |  |  |  |

Column meanings:

""" + "\n".join(f"- `{c}`: {d}" for c, d in MATRIX_COLUMNS) + """
""",
    "attribution-table.md": """# Attribution table

One row per bad sample, never per category. A table of category totals cannot be audited;
a table of samples can.

| {" | ".join(c for c, _ in ATTR_COLUMNS)} |
|{"|".join("---" for _ in ATTR_COLUMNS)}|
""" + "\n".join(f"|  |  |  |  |  |" for _ in range(2)) + """

Column meanings:

""" + "\n".join(f"- `{c}`: {d}" for c, d in ATTR_COLUMNS) + """

The four attributions are deliberately not "model" and "not model": a bad answer with no
model in the loop and a bad answer the model produced are different engineering problems,
and the counts in this book (data 7 / ontology 17 / implementation 6 / model 0) only
became interpretable once those four were separated.
""",
}


def load_eval_rows() -> list[dict]:
    """Real rows: chapter 12's policy grid, both denominators side by side."""
    path = ROOT / "runs" / "12-degradation" / "metrics.json"
    grid = json.loads(path.read_text(encoding="utf-8"))["grid"]
    rows = []
    for cell in grid:
        for name, block in (("faults", cell["faults"]), ("real", cell["real"])):
            rows.append(
                {
                    "arm": f"{cell['on_error']}/{cell['on_warn']} on {name}",
                    "denominator": name,
                    "records": block["records"],
                    "admitted": block["admitted"],
                    "uncertain": block["admitted_uncertain"],
                    "refused": block["refused"],
                    "dropped": block["dropped"],
                    "silent": block["silent"],
                    "rate": round(block["silent"] / block["records"] * 100, 2),
                }
            )
    return rows


def load_attr_rows() -> list[dict]:
    """Real rows: the 30 bad samples chapter 17 attributes, one row each.

    Read from the samples file rather than from chapter 17's metrics, because that file
    keeps per-sample evidence and the metrics only keep the totals - and a table of totals
    is the thing this template exists to replace.
    """
    from .attribution import load_samples

    rows = []
    for sample in load_samples():
        rows.append(
            {
                "sample": sample["id"],
                "class": sample["class"],
                "attribution": sample["attribution"],
                "evidence": sample.get("evidence") or "",
                "fixed_by": sample.get("verify") or "",
            }
        )
    return rows


def lint_eval(rows: list[dict]) -> list[str]:
    """Four checks, each one a mistake this book has made or nearly published."""
    problems: list[str] = []
    for i, r in enumerate(rows):
        label = f"row {i + 1} ({r.get('arm', '?')})"
        parts = ("admitted", "uncertain", "refused", "dropped")
        total = sum(int(r.get(c, 0) or 0) for c in parts)
        if total != int(r.get("records", 0) or 0):
            problems.append(f"sum: {label} counts add to {total}, records says {r.get('records')}")
        denom = int(r.get("denominator") or 0) if isinstance(r.get("denominator"), int) else None
        if not r.get("denominator"):
            problems.append(f"denominator: {label} does not say what its rate is a rate of")
        elif denom is not None and denom != int(r.get("records", 0) or 0):
            problems.append(f"denominator: {label} denominator {denom} != records {r.get('records')}")
        elif not isinstance(r.get("denominator"), int) and not str(r.get("denominator", "")).strip():
            problems.append(f"denominator: {label} is empty")
        rate = r.get("rate")
        if rate is not None:
            records = int(r.get("records", 0) or 0)
            expected = (int(r.get("silent", 0) or 0) / records * 100) if records else None
            if expected is None:
                problems.append(f"rate: {label} has a rate but no records")
            elif abs(float(rate) - expected) > 0.5:
                problems.append(f"rate: {label} says {rate}%, its counts say {expected:.2f}%")
    denominators = {str(r.get("denominator")) for r in rows if r.get("denominator")}
    if len(denominators) > 1:
        pooled = sum(int(r.get("silent", 0) or 0) for r in rows)
        total = sum(int(r.get("records", 0) or 0) for r in rows)
        # Not a lint failure: a legal table. It is a warning because the book's 91% mistake
        # was exactly this sum, computed over two populations and reported as one rate.
        problems.append(
            f"warning: rows carry {len(denominators)} denominators ({', '.join(sorted(denominators))}) "
            f"over {len(rows)} arms that re-judge the same records; pooling them would report "
            f"{pooled}/{total} = {pooled / total * 100:.1f}%, which is a rate of neither population"
        )
    return problems


def lint_attr(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    for i, r in enumerate(rows):
        label = f"row {i + 1} ({r.get('sample', '?')})"
        if not r.get("attribution"):
            problems.append(f"attribution: {label} has no attribution")
        if not r.get("evidence"):
            problems.append(f"evidence: {label} has no evidence")
        if r.get("attribution") and r.get("attribution") not in ("data", "ontology", "implementation", "model"):
            problems.append(f"attribution: {label} says {r.get('attribution')!r}, outside the four classes")
    return problems


def lint_definitions(rows: list[dict]) -> list[str]:
    problems: list[str] = []
    for i, r in enumerate(rows):
        label = f"row {i + 1} ({r.get('metric', '?')})"
        if not r.get("denominator"):
            problems.append(f"denominator: {label} does not name its population")
        if r.get("label") not in ("measured", "derived", "declared"):
            problems.append(f"label: {label} says {r.get('label')!r}, not one of the three")
        if not r.get("source"):
            problems.append(f"source: {label} cannot be recomputed and does not say why")
    return problems


def load_definition_rows() -> list[dict]:
    """Real rows: chapter 15's ledger, which is where these labels come from."""
    path = ROOT / "runs" / "15-ledger" / "metrics.json"
    ledger = json.loads(path.read_text(encoding="utf-8"))
    v = ledger["validation"]
    return [
        {"metric": "validation_p95", "definition": "95th percentile of per-record check time",
         "denominator": f"{v['n']} samples", "label": "measured", "source": "runs/15-ledger/metrics.json"},
        {"metric": "validation_per_1000_docs", "definition": "batch time x 1000 / records",
         "denominator": "1,000 records", "label": "derived", "source": "runs/15-ledger/metrics.json"},
        {"metric": "expert_review_hours", "definition": "time a person spends deciding flagged records",
         "denominator": "none - no time log exists", "label": "declared", "source": "declared: no time log"},
    ]


def planted_defects(rows: list[dict], attr_rows: list[dict]) -> dict:
    """Three deliberate breakages, to prove each check fires rather than assuming it does."""
    broken_sum = [dict(rows[0]), dict(rows[0])]
    broken_sum[0]["refused"] = int(broken_sum[0]["refused"]) + 1

    broken_rate = [dict(rows[0])]
    broken_rate[0]["rate"] = round(float(broken_rate[0]["rate"]) + 7, 2)

    broken_evidence = [dict(attr_rows[0])] if attr_rows else [{}]
    broken_evidence[0]["evidence"] = ""

    return {
        "sum": lint_eval(broken_sum),
        "rate": lint_eval(broken_rate),
        "evidence": lint_attr(broken_evidence),
    }


def run(out: Path) -> dict:
    eval_rows = load_eval_rows()
    attr_rows = load_attr_rows()

    templates = ROOT / "templates"
    templates.mkdir(exist_ok=True)
    for name, body in TEMPLATES.items():
        (templates / name).write_text(body, encoding="utf-8")

    eval_problems = lint_eval(eval_rows)
    attr_problems = lint_attr(attr_rows)
    def_problems = lint_definitions(load_definition_rows())
    defects = planted_defects(eval_rows, attr_rows)

    result = {
        "eval_rows": len(eval_rows),
        "eval_problems": eval_problems,
        "attr_rows": len(attr_rows),
        "attr_problems": attr_problems,
        "attr_totals": {
            k: sum(1 for r in attr_rows if r["attribution"] == k)
            for k in ("data", "ontology", "implementation", "model")
        },
        "definition_problems": def_problems,
        "templates": sorted(TEMPLATES),
        "planted_defects": defects,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    lines = [
        "# 附录 C · 四张模板与本仓库的实测行",
        "",
        f"评测表：{r['eval_rows']} 行（第 12 章那个 4 × 2 网格，两个分母并排）。",
        f"归因表：{r['attr_rows']} 行，分布 {r['attr_totals']}。",
        "",
        "## 模板自检",
        "",
        "```text",
        f"eval table:        {r['eval_rows']} rows, {len(r['eval_problems'])} problem(s)",
        f"attribution table: {r['attr_rows']} rows, {len(r['attr_problems'])} problems, {r['attr_totals']}",
        f"definitions table:  3 rows, {len(r['definition_problems'])} problems",
        "```",
        "",
        "",
        f"- 评测表问题：{len(r['eval_problems'])} 条",
    ]
    for p in r["eval_problems"]:
        lines.append(f"  - {p}")
    lines.append(f"- 归因表问题：{len(r['attr_problems'])} 条")
    for p in r["attr_problems"]:
        lines.append(f"  - {p}")
    lines.append(f"- 口径表问题：{len(r['definition_problems'])} 条")
    for p in r["definition_problems"]:
        lines.append(f"  - {p}")
    lines.append(f"- 模板文件：{', '.join(r['templates'])}")
    lines += ["", "## 故意弄坏的三种表，各自被抓到", ""]
    for kind, problems in r["planted_defects"].items():
        lines.append(f"- **{kind}**：{problems[0] if problems else '没抓到——这条检查是假的'}")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "C-eval-templates")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
