#!/usr/bin/env python3
"""Chapter 10's measurement: the workshop, run as a computation instead of a meeting.

The thesis is an order: write the questions the business must answer first, derive the classes and
relations from them. Done the other way round - look at the data, model what is there - you get a
diagram that is faithful to the source and answers nothing in particular, and nobody ever notices
because the diagram never gets asked anything.

So this module keeps the eighteen competency questions as data, resolves each one against the
actual record schema, and reports what the CQ-first order costs and saves:

  demanded     schema fields at least one question needs          - these must be modelled
  unused       schema fields no question needs                    - these are the data-first tax
  blocked      questions no schema field can answer               - these need a source, not a class

It also writes the two deliverables to `runs/10-workshop/`: the CQ template and this session's
record, and checks that every stage in the record names an artefact that exists.

Run: `python3 -m cbg.workshop --out runs/10-workshop`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import extract as source

ROOT = Path(__file__).resolve().parent.parent

# Eighteen competency questions. `needs` is the evidence: a token that is a schema field (or a
# relation, prefixed with @) can be modelled; anything else cannot be answered from this batch at
# all, and is reported as blocked rather than quietly dropped.
COMPETENCY = [
    ("CQ01", "Which LEI belongs to this legal name?", ["legalName"]),
    ("CQ02", "Which entities does this alias resolve to?", ["otherNames", "@alias->entity"]),
    ("CQ03", "Is this LEI well formed and still issued?", ["lei", "registrationStatus"]),
    ("CQ04", "Which jurisdiction is this entity registered in?", ["jurisdiction"]),
    ("CQ05", "When does this registration come up for renewal?", ["nextRenewalDate", "lastUpdateDate"]),
    ("CQ06", "Which entities match a sanctions listing by name?", ["otherNames", "@alias->listing"]),
    ("CQ07", "Which entities have an address in country X?", ["legalAddress"]),
    ("CQ08", "Which entities changed status since date D?", ["lastUpdateDate", "registrationStatus"]),
    ("CQ09", "Which aliases are written in a non-Latin script?", ["otherNames", "legalNameLang"]),
    ("CQ10", "Which entities are flagged non-conforming?", ["conformityFlag"]),
    ("CQ11", "Which entities are ACTIVE with a LAPSED registration?", ["entityStatus", "registrationStatus"]),
    ("CQ12", "Which entities have no alias at all?", ["otherNames"]),
    ("CQ13", "Who is the legal parent of this entity?", ["parentLei", "@entity->entity"]),
    ("CQ14", "What is the ownership chain up to the ultimate parent?", ["parentLei", "@entity->entity"]),
    ("CQ15", "Which entities were registered before 2015?", ["creationDate"]),
    ("CQ16", "What was this entity's address at a given date?", ["@address_history"]),
    ("CQ17", "Which legal forms dominate in each jurisdiction?", ["legalForm", "jurisdiction"]),
    ("CQ18", "Which entities appear on both a sanctions list and a registry?", ["lei", "@alias->listing"]),
]

# The workshop as a timeline. Each stage names the artefact it must leave behind, because a
# stage that produces nothing is a conversation, not a stage.
STAGES = [
    ("S0", "15 min", "corpus in hand: one batch, pinned, with its licence", "runs/10-workshop/workshop-record.md"),
    ("S1", "60 min", "eighteen competency questions, ranked by who will read the answer", "runs/10-workshop/cq-template.md"),
    ("S2", "30 min", "classes and relations derived from the questions", "runs/10-workshop/workshop-record.md"),
    ("S3", "30 min", "the fields no question needs, listed and left out", "runs/10-workshop/workshop-record.md"),
    ("S4", "30 min", "the blocked questions, with the source each one would need", "runs/10-workshop/workshop-record.md"),
    ("S5", "15 min", "the six tests of chapter 4 answered in writing", "runs/10-workshop/workshop-record.md"),
]


# Fields that no competency question asks about but a constraint reads. Listed by hand because the
# constraint functions take a dict, so the dependency is in the code rather than in its signature.
# Honest reading: "no question needs it" does not mean "drop it".
CONSTRAINT_NEEDS = {
    "initialRegistrationDate": "C4",
    "lastUpdateDate": "C4 and C5",
    "entityStatus": "C3 and C5",
    "registrationStatus": "C3 and C5",
    "jurisdiction": "C3",
    "legalAddress": "C3",
    "headquartersAddress": "C3",
    "legalName": "C2",
    "lei": "C1",
    "category": "C3",
    "legalForm": "C3",
    "registeredAs": "C3",
}


def schema_fields(records: list[dict]) -> list[str]:
    keys: set[str] = set()
    for r in records:
        keys.update(r.keys())
    keys.discard("spans")
    keys.discard("source")
    return sorted(keys)


def resolve(records: list[dict]) -> dict:
    fields = schema_fields(records)
    known = set(fields)
    demanded: set[str] = set()
    relations: set[str] = set()
    blocked: list[dict] = []

    for cid, question, needs in COMPETENCY:
        missing = []
        for token in needs:
            if token.startswith("@"):
                relations.add(token)
                if token in ("@address_history",):
                    missing.append(token)
            elif token in known:
                demanded.add(token)
            else:
                missing.append(token)
        if missing:
            blocked.append({"id": cid, "question": question, "missing": missing})

    unused = sorted(known - demanded)
    needed_by_nobody = [f for f in unused if f not in CONSTRAINT_NEEDS]
    unused_but_constrained = {f: CONSTRAINT_NEEDS[f] for f in unused if f in CONSTRAINT_NEEDS}
    return {
        "unused_but_constrained": unused_but_constrained,
        "needed_by_nobody": needed_by_nobody,
        "needed_by_nobody_count": len(needed_by_nobody),
        "fields": len(fields),
        "demanded": sorted(demanded),
        "demanded_count": len(demanded),
        "unused": unused,
        "unused_count": len(unused),
        "relations": sorted(relations),
        "questions": len(COMPETENCY),
        "blocked": blocked,
        "blocked_count": len(blocked),
        "answerable_count": len(COMPETENCY) - len(blocked),
    }


def artefacts() -> dict:
    missing = [
        {"stage": s, "artifact": a}
        for s, _minutes, _what, a in STAGES
        if not (ROOT / a).is_file()
    ]
    return {"declared": len(STAGES), "present": len(STAGES) - len(missing), "missing": missing}


def template() -> str:
    rows = "\n".join(f"| {cid} | {q} | {', '.join(n)} |" for cid, q, n in COMPETENCY)
    return f"""# Competency question template (chapter 10)

Fill the third column before anything else. A question whose `needs` column names nothing you
have is not a question to answer — it is a source to find.

| id | question | needs |
|---|---|---|
{rows}
"""


def render(r: dict) -> str:
    res = r["resolve"]
    lines = [
        "# 第 10 章 · 建模工作坊：从十八个问题反推模型",
        "",
        f"- 问题 {res['questions']} 条，其中 **{res['answerable_count']}** 条有字段可答、**{res['blocked_count']}** 条无米下锅",
        f"- 记录字段 {res['fields']} 个：被问到 **{res['demanded_count']}** 个，**{res['unused_count']}** 个没有任何问题需要",
        f"- 这 {res['unused_count']} 个里，{len(res['unused_but_constrained'])} 个被约束拉着（{', '.join(f'{k}→{v}' for k, v in res['unused_but_constrained'].items()) or '无'}），"
        f"**{res['needed_by_nobody_count']}** 个既没有问题要、也没有约束用：{', '.join(res['needed_by_nobody']) or '无'}",
        f"- 被要求的关系 {len(res['relations'])} 条：{', '.join(res['relations'])}",
        f"- 阶段 {r['artefacts']['declared']} 个，产出物到位 {r['artefacts']['present']} 个",
        "",
        "## 没有任何问题需要的字段",
        "",
        "、".join(res["unused"]) or "（无）",
        "",
        "## 无米下锅的问题",
        "",
    ]
    for b in res["blocked"]:
        lines.append(f"- {b['id']} {b['question']} → 缺 {', '.join(b['missing'])}")
    return "\n".join(lines) + "\n"


def record(r: dict) -> str:
    res = r["resolve"]
    lines = [
        "# Workshop record (chapter 10)",
        "",
        "| stage | time box | what it must produce | artefact |",
        "|---|---|---|---|",
    ]
    for stage, minutes, what, artifact in STAGES:
        lines.append(f"| {stage} | {minutes} | {what} | `{artifact}` |")
    lines += [
        "",
        "## Outcome of this session",
        "",
        f"- questions: {res['questions']} ({res['answerable_count']} answerable, {res['blocked_count']} blocked)",
        f"- fields demanded: {res['demanded_count']} of {res['fields']} ({res['unused_count']} never asked for)",
        f"- relations demanded: {', '.join(res['relations'])}",
        "",
        "## Fields no question needs",
        "",
        ", ".join(res["unused"]) or "(none)",
        "",
        "Still read by a constraint (so not droppable): "
        + (", ".join(f"{k} ({v})" for k, v in res["unused_but_constrained"].items()) or "(none)"),
        "",
        "Needed by no question and no constraint: "
        + (", ".join(res["needed_by_nobody"]) or "(none)"),
        "",
        "## Blocked questions",
        "",
    ]
    for b in res["blocked"]:
        lines.append(f"- {b['id']} {b['question']} needs {', '.join(b['missing'])}")
    return "\n".join(lines) + "\n"


def run(out: Path) -> dict:
    records = source.load_lease()
    out.mkdir(parents=True, exist_ok=True)
    (out / "cq-template.md").write_text(template(), encoding="utf-8")
    resolved = resolve(records)
    result = {"resolve": resolved, "artefacts": None}
    (out / "workshop-record.md").write_text(record(result), encoding="utf-8")
    result["artefacts"] = artefacts()
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "10-workshop")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
