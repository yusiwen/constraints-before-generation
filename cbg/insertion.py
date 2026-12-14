#!/usr/bin/env python3
"""Chapter 6's measurement: the same constraint, inserted at three different places.

The chapter's claim is that prompt instructions, constrained decoding and
post-validation each block something and leak something, and that at least two
layers have to be present at once. The interesting part is not the taxonomy but the
numbers, so each layer is implemented as a function over the same 400 records and the
same 40 injected faults, and the leaks are counted:

  prompt_only    an instruction in the prompt. It enforces nothing, so by construction
                 it catches none of the 40 - and the size of its leak cannot be
                 measured here at all, because there is no model client in this
                 repository. That is stated rather than simulated: pretending to
                 measure a prompt would be the exact failure the book argues against.
  decoding       a grammar check on the *string form* of each value: shape and closed
                 sets. This is what constrained decoding can do. It cannot compute a
                 checksum, cannot compare two fields, cannot see another record.
  post_validation the constraint layer from `schema.py`, run after the value exists.

Then the measurement that decides the chapter: post-validation is only as good as its
input. Chapter 11 measured 9 records lost to a comma in the legal name. Those 9 never
arrive, so post-validation cannot flag them - its count silently drops while every
check stays green. The only layer that sees it is a counter that compares records in
with records out, which is why the chapter says the second layer is not a second
validator.

Run: `python3 -m cbg.insertion --out runs/6-insertion`
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import extract as source
from . import schema
from .experiments import build_faults
from .extraction import diff, extract_csv, render_csv

ROOT = Path(__file__).resolve().parent.parent

# What a grammar can check without understanding the value: shape and membership.
LEI_SHAPE = re.compile(r"^[A-Z0-9]{18}[0-9]{2}$")
DATE_SHAPE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def decoding_violations(record: dict) -> list[str]:
    """Shape-level enforcement only. Deliberately generous to the layer: anything a
    grammar could plausibly check is included, so the leak reported below is a floor,
    not a ceiling, on what constrained decoding misses."""
    out = []
    if not LEI_SHAPE.match(str(record.get("lei") or "")):
        out.append("lei:shape")
    if not str(record.get("legalName") or "").strip():
        out.append("legalName:empty")
    if record.get("entityStatus") not in schema.ENTITY_STATUS:
        out.append("entityStatus:set")
    if record.get("registrationStatus") not in schema.REGISTRATION_STATUS:
        out.append("registrationStatus:set")
    for f in ("legalAddress", "headquartersAddress"):
        country = (record.get(f) or {}).get("country")
        if country is not None and country not in schema.ISO3166:
            out.append(f"{f}.country:set")
    for f in ("initialRegistrationDate", "lastUpdateDate", "nextRenewalDate"):
        v = record.get(f)
        if v is not None and not DATE_SHAPE.match(str(v)):
            out.append(f"{f}:shape")
    return out


def caught(faults: list[dict], detector) -> list[dict]:
    return [f for f in faults if detector(f["record"])]


def run(out: Path) -> dict:
    records = source.load_lease()
    faults = build_faults(records)

    layers = {
        "prompt_only": {
            "detector": "none - an instruction is not an enforcement mechanism",
            "faults_caught_of_40": 0,
            "real_records_flagged": 0,
            "leaked_fault_kinds": sorted({f["kind"] for f in faults}),
            "measurable_here": False,
            "note": (
                "a prompt's leak rate needs a model; this repository has no model client, "
                "so the layer is reported as zero enforcement rather than given a fake number"
            ),
        },
        "decoding": {
            "detector": "shape and closed sets on the string form",
            "faults_caught_of_40": len(caught(faults, decoding_violations)),
            "real_records_flagged": sum(1 for r in records if decoding_violations(r)),
            "leaked_fault_kinds": sorted(
                {f["kind"] for f in faults if not decoding_violations(f["record"])}
            ),
            "measurable_here": True,
        },
        "post_validation": {
            "detector": "the five constraints in schema.py",
            "faults_caught_of_40": len(caught(faults, lambda r: schema.check(r))),
            "real_records_flagged": sum(1 for r in records if schema.check(r)),
            "leaked_fault_kinds": sorted({f["kind"] for f in faults if not schema.check(f["record"])}),
            "measurable_here": True,
        },
    }

    # The layer that is not a validator: post-validation over what survives a lossy
    # extraction (chapter 11's bare-comma format).
    arrived: list[dict] = []
    lost: list[dict] = []
    for r in records:
        got = extract_csv(render_csv(r))
        if diff(r, got):
            lost.append(r)
        else:
            arrived.append(r)

    flagged_before = sum(1 for r in records if schema.check(r))
    flagged_after = sum(1 for r in arrived if schema.check(r))
    lost_but_flagged = sum(1 for r in lost if schema.check(r))

    counting_layer = {
        "records_in": len(records),
        "records_out": len(arrived),
        "records_missing": len(lost),
        "flagged_before": flagged_before,
        "flagged_after": flagged_after,
        "flagged_records_lost": lost_but_flagged,
        "post_validation_noticed": 0,
        "counter_noticed": len(records) - len(arrived),
        "note": (
            "post-validation sees only what arrives: its flagged count falls from "
            f"{flagged_before} to {flagged_after} and no check fails"
        ),
    }

    result = {
        "records": len(records),
        "faults": len(faults),
        "layers": layers,
        "with_lossy_extraction": counting_layer,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    layers = r["layers"]
    lines = [
        "# 第 6 章 · 三个插入点各自能挡住什么",
        "",
        f"{r['records']} 条真实记录，{r['faults']} 条注入故障，同一批数据过三种机制。",
        "",
        "| 插入点 | 机制 | 抓到 40 条里的 | 真实数据标记 | 漏掉哪几类 | 可测 |",
        "|---|---|---|---|---|---|",
    ]
    for name, v in layers.items():
        lines.append(
            f"| {name} | {v['detector']} | {v['faults_caught_of_40']} | {v['real_records_flagged']} | "
            f"{', '.join(v['leaked_fault_kinds']) or '—'} | {'是' if v['measurable_here'] else '否（见下）'} |"
        )
    c = r["with_lossy_extraction"]
    lines += [
        "",
        "## 第二层不是第二个校验器，是一个计数器",
        "",
        f"换成一个会丢记录的抽取格式之后：进来 {c['records_in']} 条，到达 {c['records_out']} 条，"
        f"少了 {c['records_missing']} 条。",
        "",
        f"- 后置校验的标记数从 {c['flagged_before']} 掉到 {c['flagged_after']}，而它**什么都没发现**"
        f"（丢掉的 {c['records_missing']} 条里有 {c['flagged_records_lost']} 条本来带违规）",
        f"- 计数器发现 {c['counter_noticed']} 条",
        "",
        "校验器只能看到到达的东西；计数器看的是到达量本身。两层缺一层，另一层都会安静地失效。",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "6-insertion")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
