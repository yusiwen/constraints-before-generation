"""The two measurements batch 0 exists to produce.

1. What the real slice violates. No injection, no model: how often do the five
   constraints fire on 400 records that a public registry considers publishable?
   Whatever fires here is raw material for chapter 1, and the count is the honest
   denominator for "how bad is it out there".

2. What the layer buys, measured by ablation. Take records that pass, break one
   thing each, and see which arm lets the broken record through *silently*:
     without the ontology -> every broken record is admitted, nothing flags it
     with the ontology    -> errors are refused, warnings are flagged
   Silent admission, not admission, is the number that matters: a flagged record
   can still be caught downstream, an unflagged one cannot.
"""

from __future__ import annotations

import copy
import random
from collections import Counter, defaultdict

from . import schema
from .pipeline import run
from .validate import Policy

FAULTS_PER_KIND = 8

# One mutator per constraint kind. Each takes a record that currently passes and
# breaks exactly one thing, so the experiment cannot be explained by two faults
# cancelling out.
def _fault_type(r: dict) -> dict:
    r = copy.deepcopy(r)
    lei = r["lei"]
    r["lei"] = lei[:19] + ("A" if lei[-1] != "A" else "B")
    return r


def _fault_cardinality(r: dict) -> dict:
    r = copy.deepcopy(r)
    r["legalName"] = "   "
    return r


def _fault_range(r: dict) -> dict:
    r = copy.deepcopy(r)
    if (r.get("legalAddress") or {}).get("country"):
        r["legalAddress"]["country"] = "ZZ"
    else:
        r["entityStatus"] = "UNKNOWN"
    return r


def _fault_temporal(r: dict) -> dict:
    r = copy.deepcopy(r)
    init, last = r.get("initialRegistrationDate"), r.get("lastUpdateDate")
    r["initialRegistrationDate"], r["lastUpdateDate"] = last, init
    return r


def _fault_cross_field(r: dict) -> dict:
    r = copy.deepcopy(r)
    r["entityStatus"] = "INACTIVE"
    r["registrationStatus"] = "ISSUED"
    return r


FAULT_FOR_KIND = {
    "type": _fault_type,
    "cardinality": _fault_cardinality,
    "range": _fault_range,
    "temporal": _fault_temporal,
    "cross-field": _fault_cross_field,
}


def real_violations(records: list[dict]) -> dict:
    """Constraint firing on untouched public data."""
    by_constraint: Counter = Counter()
    by_kind: Counter = Counter()
    examples: dict[str, dict] = {}
    for rec in records:
        for v in schema.check(rec):
            by_constraint[v.constraint] += 1
            by_kind[v.kind] += 1
            examples.setdefault(v.constraint, {"lei": rec.get("lei"), "detail": v.detail, "field": v.field})
    return {
        "records": len(records),
        "violations": sum(by_constraint.values()),
        "by_constraint": dict(sorted(by_constraint.items())),
        "by_kind": dict(sorted(by_kind.items())),
        "examples": examples,
    }


def build_faults(records: list[dict], *, seed: int = 20261212, per_kind: int = FAULTS_PER_KIND) -> list[dict]:
    """Break `per_kind` records per constraint kind, deterministically."""
    clean = [r for r in records if not schema.check(r)]
    rng = random.Random(seed)
    rng.shuffle(clean)
    faults: list[dict] = []
    cursor = 0
    for kind, mutate in FAULT_FOR_KIND.items():
        for _ in range(per_kind):
            if cursor >= len(clean):
                break
            base = clean[cursor]
            cursor += 1
            broken = mutate(base)
            fired = {v.constraint for v in schema.check(broken)}
            # A fault that no constraint notices is itself a finding, not an error
            # in the experiment: it is recorded so the book can report the gap.
            faults.append(
                {
                    "kind": kind,
                    "lei": base.get("lei"),
                    "record": broken,
                    "expected_constraints": sorted(fired),
                }
            )
    return faults


def ablation(records: list[dict], listings: list[dict], *, policy: Policy | None = None, seed: int = 20261212) -> dict:
    policy = policy or Policy()
    faults = build_faults(records, seed=seed)
    fault_records = [f["record"] for f in faults]
    by_kind: dict[str, list[dict]] = defaultdict(list)
    for f in faults:
        by_kind[f["kind"]].append(f)

    arms = {}
    for name, use in (("without_ontology", False), ("with_ontology", True)):
        fault_run = run(fault_records, listings, use_ontology=use, policy=policy)
        real_run = run(records, listings, use_ontology=use, policy=policy)
        silent = 0
        refused = 0
        flagged = 0
        per_kind = defaultdict(lambda: {"silent": 0, "refused": 0, "flagged": 0, "n": 0})
        for f, d in zip(faults, fault_run.decisions):
            bucket = per_kind[f["kind"]]
            bucket["n"] += 1
            if d.state == "refused" or d.state == "dropped":
                refused += 1
                bucket["refused"] += 1
            elif d.state == "admitted_uncertain":
                flagged += 1
                bucket["flagged"] += 1
            else:
                silent += 1
                bucket["silent"] += 1
        arms[name] = {
            "faults": len(faults),
            "silently_admitted": silent,
            "refused_or_dropped": refused,
            "flagged": flagged,
            "per_kind": {k: dict(v) for k, v in sorted(per_kind.items())},
            "on_real_data": real_run.as_dict(),
        }

    uncovered = [f for f in faults if not f["expected_constraints"]]
    return {
        "seed": seed,
        "faults_per_kind": len(faults) // max(len(by_kind), 1),
        "arms": arms,
        "faults_no_constraint_noticed": len(uncovered),
        "real_violations": real_violations(records),
    }
