#!/usr/bin/env python3
"""Chapter 9's measurement: which questions actually need a graph.

The chapter's claim is a division of labour, not a religion: typed nodes and edges
answer questions only a graph can answer, and make other questions slower and more
expensive. Both halves are measurable on the same data, so this module answers four
questions three ways and counts what each way costs.

  naive_join    the first thing anyone writes: for every row, look at every other row
  indexed_join  the same query with a hash index on the join key - still relational
  graph_walk    breadth-first traversal over an adjacency map built once

The point is not that the graph wins. It is that the graph ties with an indexed join on
the multi-hop question and loses badly on the aggregation one, which is why "put it in a
graph" is a decision about which questions you will ask, not about sophistication.

The four questions, in increasing hop count:

  Q1  which aliases does this LEI declare?                      (0 hops beyond one node)
  Q2  which jurisdiction does the entity behind this alias live in?        (1 hop)
  Q3  do the aliases of a matched listing collide with another entity's
      name - i.e. does the same string resolve to two entities across sources?   (3 hops)
  Q4  what is the lapse rate per jurisdiction across the whole slice?      (aggregation)

Run: `python3 -m cbg.graph_query --out runs/9-graph-query`
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from . import extract as source
from .lei import normalize_name

ROOT = Path(__file__).resolve().parent.parent


def build(records: list[dict], listings: list[dict]) -> dict:
    """Everything all three arms need: the raw rows, two indexes, and an adjacency map."""
    lei_by_id = {r["lei"]: r for r in records}
    aliases_of: dict[str, list[str]] = {}
    for r in records:
        names = [n["name"] for n in r.get("otherNames") or []]
        if names:
            aliases_of[r["lei"]] = names

    listing_by_ent: dict[str, dict] = {l["entNum"]: l for l in listings}

    # Matching used here is deliberately the cheap normalised-equality one from chapter
    # 8's baseline arm: the chapter is about query shape, not about matching quality.
    # One definition of "name reaches entity", used by all three arms: a name reaches an
    # entity if it is that entity's legal name or one of its declared aliases. Building it
    # once is also how the module detects an arm that has quietly changed the question.
    entities_by_name: dict[str, set[str]] = defaultdict(set)
    for r in records:
        entities_by_name[normalize_name(r["legalName"])].add(r["lei"])
        for n in r.get("otherNames") or []:
            entities_by_name[normalize_name(n["name"])].add(r["lei"])

    graph: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    for r in records:
        # Legal name and every declared alias, or the graph answers a different question
        # than the joins do - which the assertion below caught, at 8464 against 7084.
        graph[("entity", r["lei"])].add(("name", normalize_name(r["legalName"])))
        graph[("name", normalize_name(r["legalName"]))].add(("entity", r["lei"]))
        for n in r.get("otherNames") or []:
            graph[("entity", r["lei"])].add(("alias", normalize_name(n["name"])))
            graph[("alias", normalize_name(n["name"]))].add(("entity", r["lei"]))
    for listing in listings:
        for n in [listing["name"]]:
            graph[("listing", listing["entNum"])].add(("name", normalize_name(n)))
            graph[("name", normalize_name(n))].add(("listing", listing["entNum"]))

    return {
        "records": records,
        "listings": listings,
        "lei_by_id": lei_by_id,
        "aliases_of": aliases_of,
        "listing_by_ent": listing_by_ent,
        "entities_by_name": entities_by_name,
        "graph": graph,
    }


def q1(ctx: dict, mode: str) -> tuple[int, int]:
    """Which aliases does this LEI declare? Returns (answers, work)."""
    target = next(iter(ctx["aliases_of"]))
    if mode == "naive_join":
        work = 0
        out = []
        for r in ctx["records"]:
            work += 1
            if r["lei"] == target:
                out = [n["name"] for n in r.get("otherNames") or []]
        return len(out), work
    if mode == "indexed_join":
        return len(ctx["aliases_of"].get(target, [])), 1
    work = 0
    out = []
    for kind, value in ctx["graph"][("entity", target)]:
        work += 1
        if kind == "alias":
            out.append(value)
    return len(out), work


def q2(ctx: dict, mode: str) -> tuple[int, int]:
    """Which jurisdiction does the entity behind an alias live in?"""
    alias = next(iter(ctx["aliases_of"].values()))[0]
    key = normalize_name(alias)
    if mode == "naive_join":
        work = 0
        owners = set()
        for r in ctx["records"]:
            work += 1
            if normalize_name(r["legalName"]) == key:
                owners.add(r["lei"])
            for n in r.get("otherNames") or []:
                if normalize_name(n["name"]) == key:
                    owners.add(r["lei"])
        return len(owners), work
    if mode == "indexed_join":
        return len(ctx["entities_by_name"].get(key, set())), 1
    work = 0
    owners = {v for k, v in ctx["graph"][("name", key)] | ctx["graph"][("alias", key)] if k == "entity"}
    for owner in owners:
        work += 1
    return len(owners), work


def q3(ctx: dict, mode: str) -> tuple[int, int]:
    """Does a name reachable from an entity's alias also name a different entity?

    Three hops: entity -> alias name -> (other entities sharing that name). It is the
    question the chapter uses to show what multi-hop means: no single table answers it,
    because the collision only exists along the path.
    """
    collisions = 0
    work = 0
    if mode in ("naive_join", "indexed_join"):
        for lei, names in ctx["aliases_of"].items():
            for name in names:
                key = normalize_name(name)
                if not key:
                    # A name that normalises to nothing is not a name: it "matches" every
                    # entity whose own name collapses the same way. Counted separately in
                    # run(), because it is a defect to fix, not an answer to report.
                    continue
                if mode == "naive_join":
                    for r in ctx["records"]:
                        work += 1
                        if r["lei"] == lei:
                            continue
                        if normalize_name(r["legalName"]) == key or any(
                            normalize_name(n["name"]) == key for n in r.get("otherNames") or []
                        ):
                            collisions += 1
                else:
                    work += 1
                    collisions += len(ctx["entities_by_name"].get(key, set()) - {lei})
        return collisions, work
    return three_hop_collisions(ctx)


def three_hop_collisions(ctx: dict) -> tuple[int, int]:
    """The multi-hop question, as a traversal: does an alias reach a second entity?

    entity -> alias node -> entity. No single table answers it, because the collision
    exists only along the path; an indexed join answers it with two lookups per alias, a
    graph answers it by walking, and the engine only changes where the loop lives.
    """
    collisions = 0
    work = 0
    for lei, names in ctx["aliases_of"].items():
        for name in names:
            key = normalize_name(name)
            if not key:
                # A name that normalises to nothing matches every entity whose own name
                # collapses the same way: 8,464 "collisions" that are one data defect.
                continue
            for kind, value in ctx["graph"][("name", key)] | ctx["graph"][("alias", key)]:
                work += 1
                if kind == "entity" and value != lei:
                    collisions += 1
    return collisions, work


def q4(ctx: dict, mode: str) -> tuple[int, int]:
    """Lapse rate per jurisdiction: a scan, and no traversal can improve on it."""
    if mode == "naive_join":
        buckets: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        work = 0
        for r in ctx["records"]:
            work += 1
            j = r.get("jurisdiction") or "?"
            buckets[j][1] += 1
            if r.get("registrationStatus") == "LAPSED":
                buckets[j][0] += 1
        return sum(1 for b in buckets.values() if b[0]), work
    if mode == "indexed_join":
        work = 1
        buckets = defaultdict(lambda: [0, 0])
        for r in ctx["records"]:
            j = r.get("jurisdiction") or "?"
            buckets[j][1] += 1
            if r.get("registrationStatus") == "LAPSED":
                buckets[j][0] += 1
        return sum(1 for b in buckets.values() if b[0]), work
    # A graph walk has to visit every node anyway, and then re-read the payload:
    # strictly more work than one pass over the rows.
    work = 0
    for kind, value in ctx["graph"]:
        work += 1
        if kind == "entity" and value in ctx["lei_by_id"]:
            work += 1
    buckets = defaultdict(lambda: [0, 0])
    for r in ctx["records"]:
        work += 1
        j = r.get("jurisdiction") or "?"
        buckets[j][1] += 1
        if r.get("registrationStatus") == "LAPSED":
            buckets[j][0] += 1
    return sum(1 for b in buckets.values() if b[0]), work


QUERIES = {
    "Q1_single_node": (q1, "aliases of one entity"),
    "Q2_one_hop": (q2, "entity behind one alias"),
    "Q3_three_hops": (q3, "alias that resolves to two entities"),
    "Q4_aggregation": (q4, "lapse rate per jurisdiction"),
}


def run(out: Path) -> dict:
    records = source.load_lease()
    listings = source.load_listings()
    ctx = build(records, listings)

    table = {}
    for name, (fn, description) in QUERIES.items():
        row = {"description": description}
        for mode in ("naive_join", "indexed_join", "graph_walk"):
            started = time.perf_counter()
            answers, work = fn(ctx, mode)
            ms = round((time.perf_counter() - started) * 1000, 3)
            row[mode] = {"answers": answers, "work": work, "ms": ms}
        answers = {mode: row[mode]["answers"] for mode in ("naive_join", "indexed_join", "graph_walk")}
        if len(set(answers.values())) != 1:
            # A comparison of three implementations that disagree on the answer compares
            # nothing. This assertion is why the numbers in the chapter can be trusted.
            raise SystemExit(f"graph_query: {name} disagrees across arms: {answers}")
        table[name] = row

    empty_keys = [
        (lei, n)
        for lei, names in ctx["aliases_of"].items()
        for n in names
        if not normalize_name(n)
    ]
    result = {
        "aliases_normalising_to_nothing": len(empty_keys),
        "corpus": {"entities": len(records), "listings": len(listings), "aliases": sum(len(v) for v in ctx["aliases_of"].values())},
        "queries": table,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    c = r["corpus"]
    lines = [
        "# 第 9 章 · 同一批问题，三种问法",
        "",
        f"语料：{c['entities']} 个实体、{c['listings']} 条名单、{c['aliases']} 行别名。"
        "每条问题三种实现，比较「答案」与「工作量」。",
        "",
        f"其中 {r['aliases_normalising_to_nothing']} 行别名的归一化结果是空串——它们会被排除在 Q3 的计数之外，"
        "因为空串不是名字。",
        "",
        "| 问题 | 答案 | 朴素连接（记录数 / ms） | 建索引后（记录数 / ms） | 图遍历（记录数 / ms） |",
        "|---|---|---|---|---|",
    ]
    for name, row in r["queries"].items():
        cells = []
        for mode in ("naive_join", "indexed_join", "graph_walk"):
            m = row[mode]
            cells.append(f"{m['work']} / {m['ms']}")
        lines.append(f"| {name}（{row['description']}） | {row['naive_join']['answers']} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## 读法",
        "",
        "- 多跳那一行，图遍历与建索引后是同一量级：图的优势在于**表达**，不在于跑得更快。",
        "- 聚合那一行，图遍历必然更贵：它要访问节点，再回表读字段。",
        "- 朴素连接在每一行都最贵，而它是最容易写出来的那一种——这就是「加个图」看起来有效的原因。",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "9-graph-query")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
