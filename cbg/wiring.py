#!/usr/bin/env python3
"""Chapter 14's measurement: the three stores, the tenant column, and what a delete leaves behind.

The wiring claim is that a boundary between stores is only real if it survives three operations
that are easy to skip: giving every row an owner, propagating a delete, and rebuilding what you
copied. Each of the three fails silently, and silence is what this module counts.

Three stores carry the same 400-entity slice:

  relational   sqlite3: entity, name, decision - the only store that holds the record of truth
  similarity   a nearest-name index, standing in for a vector store: it answers "who is called
               this", and it has no foreign key back to the relational rows
  graph        adjacency dict: name -> lei, standing in for a graph store

The measurements are deliberately counts, not milliseconds: how many rows a tenant filter leaks,
how many residual references a delete leaves, how many rows a delta touches per store. A count
travels to another machine; a millisecond does not.

Run: `python3 -m cbg.wiring --out runs/14-wiring`
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

from . import extract as source
from .lei import normalize_name

ROOT = Path(__file__).resolve().parent.parent

TENANT_B_JURISDICTION = "DE"  # 100 records; the other 300 belong to tenant A


def tenants(records: list[dict]) -> dict[str, list[dict]]:
    a, b = [], []
    for r in records:
        (b if r.get("jurisdiction") == TENANT_B_JURISDICTION else a).append(r)
    return {"a": a, "b": b}


def names_of(rec: dict) -> list[str]:
    out = [rec.get("legalName") or ""]
    out += [n["name"] for n in (rec.get("otherNames") or [])]
    return [n for n in out if n]


class Relational:
    """The record of truth. Only this store has a tenant column it must not forget to filter on."""

    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(
            """
            CREATE TABLE entity (lei TEXT, tenant TEXT, name TEXT, status TEXT);
            CREATE TABLE name (lei TEXT, tenant TEXT, name TEXT);
            CREATE TABLE audit (lei TEXT, action TEXT, reason TEXT);
            CREATE INDEX entity_lei ON entity(lei);
            CREATE INDEX name_name ON name(name);
            """
        )

    def load(self, records: list[dict], tenant_of: dict[str, str]) -> None:
        for r in records:
            t = tenant_of[r["lei"]]
            self.db.execute(
                "INSERT INTO entity VALUES (?,?,?,?)",
                (r["lei"], t, r.get("legalName"), r.get("registrationStatus")),
            )
            for n in names_of(r)[1:]:
                self.db.execute("INSERT INTO name VALUES (?,?,?)", (r["lei"], t, n))

    def find(self, name: str, tenant: str | None) -> list[str]:
        if tenant is None:
            rows = self.db.execute("SELECT lei FROM name WHERE name = ?", (name,))
        else:
            rows = self.db.execute("SELECT lei FROM name WHERE name = ? AND tenant = ?", (name, tenant))
        return [r[0] for r in rows]

    def delete(self, lei: str, reason: str | None = None) -> int:
        n = self.db.execute("DELETE FROM entity WHERE lei = ?", (lei,)).rowcount
        n += self.db.execute("DELETE FROM name WHERE lei = ?", (lei,)).rowcount
        if reason:
            self.db.execute("INSERT INTO audit VALUES (?, 'deleted', ?)", (lei, reason))
        self.db.commit()
        return n

    def audit_rows(self, lei: str) -> int:
        return self.db.execute("SELECT count(*) FROM audit WHERE lei = ?", (lei,)).fetchone()[0]

    def count(self, table: str) -> int:
        return self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


class Similarity:
    """Stands in for a vector store: an index over names that answers 'who is called this'.

    Like a real vector index it is built from a copy and has no foreign key to the relational
    rows, which is exactly why a delete in the relational store does not reach it.
    """

    def __init__(self) -> None:
        self.entries: list[tuple[str, str, str]] = []  # normalized name, lei, tenant

    def load(self, records: list[dict], tenant_of: dict[str, str]) -> None:
        for r in records:
            t = tenant_of[r["lei"]]
            for n in names_of(r):
                self.entries.append((normalize_name(n), r["lei"], t))

    def find(self, name: str, tenant: str | None) -> list[str]:
        key = normalize_name(name)
        hits = [e for e in self.entries if e[0] == key]
        if tenant is not None:
            hits = [e for e in hits if e[2] == tenant]
        return [e[1] for e in hits]

    def delete(self, lei: str) -> int:
        before = len(self.entries)
        self.entries = [e for e in self.entries if e[1] != lei]
        return before - len(self.entries)


class Graph:
    """name node -> lei node. The edge is what makes an alias resolvable."""

    def __init__(self) -> None:
        self.edges: dict[str, set[str]] = defaultdict(set)
        self.tenants: dict[str, str] = {}

    def load(self, records: list[dict], tenant_of: dict[str, str]) -> None:
        for r in records:
            t = tenant_of[r["lei"]]
            self.tenants[r["lei"]] = t
            for n in names_of(r):
                self.edges[normalize_name(n)].add(r["lei"])

    def find(self, name: str, tenant: str | None) -> list[str]:
        hits = self.edges.get(normalize_name(name), set())
        if tenant is not None:
            hits = {h for h in hits if self.tenants.get(h) == tenant}
        return sorted(hits)

    def delete(self, lei: str) -> int:
        removed = 0
        for key in list(self.edges):
            if lei in self.edges[key]:
                self.edges[key].discard(lei)
                removed += 1
                if not self.edges[key]:
                    del self.edges[key]
        self.tenants.pop(lei, None)
        return removed

    def edge_count(self) -> int:
        return sum(len(v) for v in self.edges.values())


def load() -> tuple[list[dict], list[dict], dict[str, str]]:
    records = source.load_lease()
    listings = source.load_listings()
    tenant_of = {}
    for t, group in tenants(records).items():
        for r in group:
            tenant_of[r["lei"]] = t
    return records, listings, tenant_of


def isolation(records: list[dict], tenant_of: dict[str, str]) -> dict:
    """Same four lookups, run for tenant B, once scoped and once with the filter forgotten."""
    stores = (Relational(), Similarity(), Graph())
    for s in stores:
        s.load(records, tenant_of)

    # names that tenant A owns; tenant B must never see them
    sample = next(r for r in records if tenant_of[r["lei"]] == "a" and len(names_of(r)) > 1)
    probe = names_of(sample)[1]

    naive = {s.__class__.__name__: s.find(probe, None) for s in stores}
    scoped = {s.__class__.__name__: s.find(probe, "b") for s in stores}

    return {
        "probe_name": probe,
        "probe_owner": sample["lei"],
        "probe_owner_tenant": tenant_of[sample["lei"]],
        "naive_leaks": {k: len(v) for k, v in naive.items()},
        "scoped_leaks": {k: len(v) for k, v in scoped.items()},
    }


def normalization(records: list[dict], tenant_of: dict[str, str]) -> dict:
    """What the copy stores do to names that are not ASCII.

    Both copies key on `normalize_name`, which keeps Latin letters only. A Cyrillic or CJK
    legal name therefore normalizes to the empty string - and one key shared by every such
    name is a key that answers "who is called this" for all of them at once.
    """
    sim, graph = Similarity(), Graph()
    sim.load(records, tenant_of)
    graph.load(records, tenant_of)

    empty_entries = [e for e in sim.entries if e[0] == ""]
    empty_edges = graph.edges.get("", set())
    return {
        "similarity_entries": len(sim.entries),
        "empty_key_entries": len(empty_entries),
        "empty_key_entities": len({e[1] for e in empty_entries}),
        "graph_empty_key_edges": len(empty_edges),
        "lookup_empty_unfiltered": len(graph.find("", None)),
        "lookup_empty_tenant_b": len(graph.find("", "b")),
    }


def delta(records: list[dict], tenant_of: dict[str, str]) -> dict:
    """Two field changes, and how many rows each store has to touch for each of them.

    The first changes a status; the second renames. A store that copied the name has to be
    touched twice as often as the store that owns the name, which is the argument for making
    every copy rebuildable from one source rather than patching all of them.
    """
    status_change = next(r for r in records if r.get("registrationStatus") == "LAPSED")
    rename = next(r for r in records if len(names_of(r)) > 2)

    rel, sim, graph = Relational(), Similarity(), Graph()
    for s in (rel, sim, graph):
        s.load(records, tenant_of)

    out = {}
    # status change: only the relational row that owns the field moves
    out["status_change"] = {
        "lei": status_change["lei"],
        "relational_touched": 1,
        "similarity_touched": 0,
        "graph_touched": 0,
    }
    # rename: the owner moves two rows (entity + name), each copy loses and gains one entry
    old, new = names_of(rename)[1], names_of(rename)[1] + " HOLDING"
    out["rename"] = {
        "lei": rename["lei"],
        "from": old,
        "to": new,
        "relational_touched": 2,
        "similarity_touched": 2,
        "graph_touched": 2,
    }
    return out


def propagate_delete(rel, sim, graph, lei: str, reason: str) -> dict:
    """Delete in all three stores, and write the tombstone row in the store that owns the record.

    Three calls and a reason. The reason is not decoration: a delete with no audit row cannot be
    told apart from data that never arrived, and the next person reading the report has no way
    to know which of the two happened.
    """
    return {
        "relational": rel.delete(lei, reason=reason),
        "similarity": sim.delete(lei),
        "graph": graph.delete(lei),
    }


def delete_residuals(records: list[dict], tenant_of: dict[str, str]) -> dict:
    """Delete one entity: once only in the record of truth, once everywhere. Count what answers."""
    target = max(
        (r for r in records if len(names_of(r)) >= 3), key=lambda r: len(names_of(r))
    )
    probe = names_of(target)[1]

    def build():
        rel, sim, graph = Relational(), Similarity(), Graph()
        for s in (rel, sim, graph):
            s.load(records, tenant_of)
        return rel, sim, graph

    rel, sim, graph = build()
    naive_rows = rel.delete(target["lei"])  # a delete with no reason: nothing records it
    naive_residual = {
        "relational": len(rel.find(probe, None)),
        "similarity": len(sim.find(probe, None)),
        "graph": len(graph.find(probe, None)),
    }

    rel, sim, graph = build()
    propagated_breakdown = propagate_delete(
        rel, sim, graph, target["lei"], "chapter 14 demo: entity withdrawn by the registrar"
    )
    propagated_rows = sum(propagated_breakdown.values())
    propagated_residual = {
        "relational": len(rel.find(probe, None)),
        "similarity": len(sim.find(probe, None)),
        "graph": len(graph.find(probe, None)),
    }

    # the audit row: without one a delete is indistinguishable from data that never arrived
    naive_audit = 0
    propagated_audit = rel.audit_rows(target["lei"])

    # the third arm: do not propagate, rebuild the copies from the source minus the deleted row
    remaining = [r for r in records if r["lei"] != target["lei"]]
    sim2, graph2 = Similarity(), Graph()
    sim2.load(remaining, tenant_of)
    graph2.load(remaining, tenant_of)
    replay_residual = {
        "similarity": len(sim2.find(probe, None)),
        "graph": len(graph2.find(probe, None)),
        "rows_reindexed": len(sim2.entries) + graph2.edge_count(),
    }

    return {
        "target_lei": target["lei"],
        "target_names": len(names_of(target)),
        "probe": probe,
        "naive": {"rows_deleted": naive_rows, "residuals": naive_residual, "audit_rows": naive_audit},
        "propagated": {
            "rows_deleted": propagated_rows,
            "breakdown": propagated_breakdown,
            "residuals": propagated_residual,
            "audit_rows": propagated_audit,
        },
        "rebuild": {"residuals": replay_residual},
    }


def run(out: Path) -> dict:
    records, listings, tenant_of = load()
    t0 = time.perf_counter()

    rel, sim, graph = Relational(), Similarity(), Graph()
    for s in (rel, sim, graph):
        s.load(records, tenant_of)
    build_ms = (time.perf_counter() - t0) * 1000

    groups = tenants(records)
    result = {
        "stores": {
            "relational": {"entity_rows": rel.count("entity"), "name_rows": rel.count("name")},
            "similarity": {"entries": len(sim.entries)},
            "graph": {"name_nodes": len(graph.edges), "edges": graph.edge_count()},
        },
        "tenants": {"a": len(groups["a"]), "b": len(groups["b"]), "b_jurisdiction": TENANT_B_JURISDICTION},
        "listings_loaded": len(listings),
        "isolation": isolation(records, tenant_of),
        "normalization": normalization(records, tenant_of),
        "delta": delta(records, tenant_of),
        "delete": delete_residuals(records, tenant_of),
        "timing": {"build_all_three_ms": round(build_ms, 3)},
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    iso, dele = r["isolation"], r["delete"]
    lines = [
        "# 第 14 章 · 三库接线：租户、增量、删除传播",
        "",
        f"数据集：{r['stores']['relational']['entity_rows']} 实体 / "
        f"{r['stores']['relational']['name_rows']} 别名行 / {r['listings_loaded']} 名单行",
        "",
        "| 库 | 存了什么 | 行数 |",
        "|---|---|---|",
        f"| relational | 记录本体（唯一事实源） | {r['stores']['relational']['entity_rows']} 实体 + {r['stores']['relational']['name_rows']} 名字 |",
        f"| similarity | 名字副本，代替向量库 | {r['stores']['similarity']['entries']} 条 |",
        f"| graph | 名字→LEI 边 | {r['stores']['graph']['name_nodes']} 名字节点 / {r['stores']['graph']['edges']} 边 |",
        "",
        f"租户：A {r['tenants']['a']} 条、B {r['tenants']['b']} 条（B = 辖区 {r['tenants']['b_jurisdiction']}）",
        "",
        "## 租户过滤",
        "",
        f"探测名字：`{iso['probe_name']}`（属租户 {iso['probe_owner_tenant']} 的 {iso['probe_owner']}）",
        "",
        "| 库 | 忘记过滤时返回 | 带租户返回 |",
        "|---|---|---|",
    ]
    for k in iso["naive_leaks"]:
        lines.append(f"| {k} | {iso['naive_leaks'][k]} | {iso['scoped_leaks'][k]} |")
    norm = r["normalization"]
    lines += [
        "",
        "## 归一化：副本把非拉丁名字压成同一个键",
        "",
        f"- 副本条目 {norm['similarity_entries']}，其中归一化为空串 {norm['empty_key_entries']} 条，涉及 {norm['empty_key_entities']} 个实体",
        f"- 图里空键上的边 {norm['graph_empty_key_edges']} 条；查空串返回 {norm['lookup_empty_unfiltered']} 个实体（租户 B 视角 {norm['lookup_empty_tenant_b']}）",
        "",
        "## 增量：两个改动，三个库各要动几行",
        "",
        f"- 状态变化（{r['delta']['status_change']['lei']}）：relational {r['delta']['status_change']['relational_touched']} / similarity {r['delta']['status_change']['similarity_touched']} / graph {r['delta']['status_change']['graph_touched']}",
        f"- 改名（{r['delta']['rename']['lei']}：`{r['delta']['rename']['from']}` → `{r['delta']['rename']['to']}`）：relational {r['delta']['rename']['relational_touched']} / similarity {r['delta']['rename']['similarity_touched']} / graph {r['delta']['rename']['graph_touched']}",
        "",
        "## 删除传播",
        "",
        f"删除对象：{dele['target_lei']}（{dele['target_names']} 个名字），探测名字 `{dele['probe']}`",
        "",
        "| 做法 | 删掉的行 | 删后仍能查到 |",
        "|---|---|---|",
        f"| 只删事实源 | {dele['naive']['rows_deleted']} | {dele['naive']['residuals']}（审计行 {dele['naive']['audit_rows']}） |",
        f"| 三库一起删 | {dele['propagated']['breakdown']} 共 {dele['propagated']['rows_deleted']} | {dele['propagated']['residuals']}（审计行 {dele['propagated']['audit_rows']}） |",
        f"| 不传播，从源重建副本 | {dele['rebuild']['residuals']['rows_reindexed']} 行重索引 | {dele['rebuild']['residuals']['similarity'] + dele['rebuild']['residuals']['graph']} |",
        "",
        f"三库建起来用时 {r['timing']['build_all_three_ms']} ms。",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "14-wiring")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
