#!/usr/bin/env python3
"""Chapter 11's measurement: where an extraction pipeline loses information.

The chapter's argument is that a pipeline is not the model plus some glue. It has
stages, and each stage has its own way of being wrong:

    render -> extract -> normalise -> validate -> attribute

The repository has no model client, so the extractor here is a rule-based stub that
parses text. That is not a shortcut around the hard part; it is the point. A
deterministic extractor makes the pipeline's *structural* losses visible before a
model's stochastic losses are added on top. Whatever a model adds sits on top of
these numbers, not instead of them.

Two formats are measured against each other, because the first decision in a pipeline
is not the model but the paper it reads:

  labelled_pipe   "Legal name: ... | Jurisdiction: RU | ..."
  csv_unquoted    "...,...,RU,..."   - no quoting, the format everyone writes first

Nine legal names in this slice contain a comma and 94 contain a double quote. In the
comma format the quoted names do not shift columns; they keep their quote characters,
so the extracted name differs from the stored name while both look perfectly legal to
a constraint checker. That is the number the chapter is built around: wrong values
that pass validation, because the only thing that could have noticed was the value.

Run: `python3 -m cbg.extraction --out runs/11-extraction`
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import extract as source
from . import schema

ROOT = Path(__file__).resolve().parent.parent

FIELDS = ("lei", "legalName", "jurisdiction", "entityStatus", "registrationStatus", "nextRenewalDate")

FIELD_LABEL = {
    "lei": "LEI",
    "legalName": "Legal name",
    "jurisdiction": "Jurisdiction",
    "entityStatus": "Entity status",
    "registrationStatus": "Registration status",
    "nextRenewalDate": "Next renewal",
}


def render_labelled(record: dict) -> str:
    """Format A: labelled fields, pipe-separated. No legal name in this data contains
    a pipe (measured below), so this format is lossless by construction."""
    parts = []
    for f in FIELDS:
        v = record.get(f)
        parts.append(f"{FIELD_LABEL[f]}: {'' if v is None else v}")
    return " | ".join(parts)


def extract_labelled(text: str) -> dict:
    out: dict = {}
    for f in FIELDS:
        m = re.search(rf"{re.escape(FIELD_LABEL[f])}:\s*([^|]*)", text)
        out[f] = m.group(1).strip() if m else None
    return out


def extract_labelled_spans(text: str) -> dict[str, tuple[str, int, int] | None]:
    """Same parse, but every value carries the offsets it came from.

    A span is a promise: re-reading the document at those offsets must return the
    value. That promise is what makes an extraction auditable - and it is checkable
    without a model, which is why the pipeline records spans from the first version
    rather than adding them later.
    """
    out: dict[str, tuple[str, int, int] | None] = {}
    for f in FIELDS:
        m = re.search(rf"{re.escape(FIELD_LABEL[f])}:\s*([^|]*)", text)
        if not m:
            out[f] = None
            continue
        raw = m.group(1)
        lead = len(raw) - len(raw.lstrip())
        start = m.start(1) + lead
        end = start + len(raw.strip())
        out[f] = (raw.strip(), start, end)
    return out


def render_csv(record: dict) -> str:
    """Format B: comma separated, no quoting - the format everyone writes first."""
    return ",".join("" if record.get(f) is None else str(record.get(f)) for f in FIELDS)


def extract_csv(text: str) -> dict:
    parts = text.split(",")
    return {f: (parts[i] if i < len(parts) else None) for i, f in enumerate(FIELDS)}


ARMS = {
    "labelled_pipe": (render_labelled, extract_labelled),
    "csv_unquoted": (render_csv, extract_csv),
}


def diff(record: dict, got: dict) -> dict[str, tuple]:
    wrong: dict[str, tuple] = {}
    for f in FIELDS:
        want = record.get(f)
        want_s = "" if want is None else str(want)
        if (got.get(f) or "") != want_s:
            wrong[f] = (want_s, got.get(f))
    return wrong


def delimiter_profile(records: list[dict]) -> dict:
    """Which characters inside a legal name can collide with a field separator."""
    hits: Counter = Counter()
    for r in records:
        name = r.get("legalName") or ""
        for ch, label in (("|", "pipe"), (":", "colon"), (";", "semicolon"), ('"', "quote"), (",", "comma")):
            if ch in name:
                hits[label] += 1
    return dict(sorted(hits.items()))


def run(out: Path) -> dict:
    records = source.load_lease()
    arms: dict[str, dict] = {}

    for name, (do_render, do_extract) in ARMS.items():
        fields_wrong: Counter = Counter()
        fields_total = 0
        loss = 0
        silent = 0
        silent_without_c3 = 0
        examples: list[dict] = []
        for r in records:
            got = do_extract(do_render(r))
            bad = diff(r, got)
            fields_total += len(FIELDS)
            for f in bad:
                fields_wrong[f] += 1
            if not bad:
                continue
            loss += 1
            if len(examples) < 3:
                examples.append({"lei": r.get("lei"), "wrong": {k: list(v) for k, v in bad.items()}})
            # The constraint layer is the only thing that could notice a wrong value.
            if not schema.check({**r, **got}):
                silent += 1
            # Counterfactual: how much of that catch rests on one constraint? C3 is
            # the only one that validates the fields a comma shift corrupts.
            if not schema.check({**r, **got}, only=("C1", "C2", "C4", "C5")):
                silent_without_c3 += 1
        wrong_fields = sum(fields_wrong.values())
        arms[name] = {
            "records_with_loss": loss,
            "record_accuracy": round(1 - loss / len(records), 4),
            "fields_checked": fields_total,
            "fields_wrong": wrong_fields,
            "field_accuracy": round(1 - wrong_fields / fields_total, 4),
            "per_field_wrong": dict(sorted(fields_wrong.items())),
            # Wrong values that no constraint noticed: the dangerous case, because a
            # legal-looking wrong value is indistinguishable from a right one.
            "silent_after_validation": silent,
            "silent_if_c3_absent": silent_without_c3,
            "examples": examples,
        }

    # Spans: the labelled parse records offsets, so every value can be re-read from
    # the document. Count how many of those promises hold.
    spans_total = 0
    spans_verified = 0
    for r in records:
        doc = render_labelled(r)
        for f, trip in extract_labelled_spans(doc).items():
            if trip is None:
                continue
            value, start, end = trip
            spans_total += 1
            if doc[start:end] == value:
                spans_verified += 1

    # Missing values must become `unknown`, not the empty string: "" is a value a
    # downstream consumer can believe, `unknown` is not.
    missing: Counter = Counter()
    records_with_missing = 0
    for r in records:
        had = False
        for f in FIELDS:
            if r.get(f) in (None, ""):
                missing[f] += 1
                had = True
        if had:
            records_with_missing += 1

    result = {
        "records": len(records),
        "spans": {"total": spans_total, "verified": spans_verified,
                  "rate": round(spans_verified / spans_total, 4) if spans_total else None},
        "missing_values": dict(sorted(missing.items())),
        "records_with_missing": records_with_missing,
        "arms": arms,
        "delimiters_in_legal_names": delimiter_profile(records),
        "stub": "rule-based parse in both arms; no model client exists in this repository",
    }

    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render_report(result), encoding="utf-8")
    return result


def render_report(r: dict) -> str:
    a = r["arms"]["labelled_pipe"]
    b = r["arms"]["csv_unquoted"]
    lines = [
        "# 第 11 章 · 抽取流水线的结构性损失",
        "",
        f"{r['records']} 条记录，两个格式，同一个规则抽取器。仓库里没有模型客户端，所以这些是流水线的**结构性**损失，"
        "不含模型的随机损失。",
        "",
        "| 格式 | 记录级准确率 | 字段级准确率 | 错值但通过校验 | 去掉 C3 后仍通过 |",
        "|---|---|---|---|---|",
        f"| labelled_pipe | {a['record_accuracy']} | {a['field_accuracy']} | "
        f"{a['silent_after_validation']} | {a['silent_if_c3_absent']} |",
        f"| csv_unquoted | {b['record_accuracy']} | {b['field_accuracy']} | "
        f"{b['silent_after_validation']} | {b['silent_if_c3_absent']} |",
        "",
        "## csv_unquoted 错在哪些字段",
        "",
        "| 字段 | 错条数 |",
        "|---|---|",
    ]
    for f, n in (b["per_field_wrong"] or {}).items():
        lines.append(f"| {f} | {n} |")
    sp = r["spans"]
    lines += [
        "",
        "## 溯源与 unknown",
        "",
        f"- span 校验：{sp['verified']} / {sp['total']} = **{sp['rate']}**（带标签格式，逐值回读文档比对）",
        f"- 缺失值：{r['records_with_missing']} 条记录至少有一个字段为空；空的分布见下",
        "",
        "| 字段 | 空值条数 |",
        "|---|---|",
    ]
    for f, n in r["missing_values"].items():
        lines.append(f"| {f} | {n} |")
    lines += ["", "## 法定名里的分隔符", "", "| 字符 | 出现条数 |", "|---|---|"]
    for k, v in r["delimiters_in_legal_names"].items():
        lines.append(f"| {k} | {v} |")
    if b["examples"]:
        lines += ["", "## 错值但通过校验的例子", ""]
        for e in b["examples"]:
            lines.append(f"- `{e['lei']}`: " + "; ".join(f"{k}: {w!r} → {g!r}" for k, (w, g) in e["wrong"].items()))
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "11-extraction")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
