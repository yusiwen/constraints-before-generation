"""One pass: extract -> match -> validate -> commit, and account for every record."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field

from . import extract, schema
from .store import Store
from .validate import Decision, Policy, decide


@dataclass
class RunResult:
    use_ontology: bool
    policy: dict
    counts: Counter = field(default_factory=Counter)
    by_constraint: Counter = field(default_factory=Counter)
    by_kind: Counter = field(default_factory=Counter)
    decisions: list[Decision] = field(default_factory=list)
    records: list[dict] = field(default_factory=list)
    matches: dict[str, list[dict]] = field(default_factory=dict)
    elapsed_s: float = 0.0
    per_record_ms: list[float] = field(default_factory=list)

    def as_dict(self) -> dict:
        n = max(self.counts.get("records", 0), 1)
        return {
            "use_ontology": self.use_ontology,
            "policy": self.policy,
            "records": self.counts.get("records", 0),
            "admitted": self.counts.get("admitted", 0),
            "admitted_uncertain": self.counts.get("admitted_uncertain", 0),
            "refused": self.counts.get("refused", 0),
            "dropped": self.counts.get("dropped", 0),
            "violations": sum(self.by_constraint.values()),
            "violations_by_constraint": dict(sorted(self.by_constraint.items())),
            "violations_by_kind": dict(sorted(self.by_kind.items())),
            "listing_matches_visible": self.counts.get("listing_matches_visible", 0),
            "elapsed_s": round(self.elapsed_s, 3),
            "ms_per_record_median": round(sorted(self.per_record_ms)[len(self.per_record_ms) // 2], 3) if self.per_record_ms else None,
            "ms_per_record_p95": round(sorted(self.per_record_ms)[int(len(self.per_record_ms) * 0.95) - 1], 3) if len(self.per_record_ms) > 5 else None,
            "share_silently_admitted": round(1 - (self.counts.get("refused", 0) + self.counts.get("admitted_uncertain", 0)) / n, 4),
        }


def run(
    records: list[dict],
    listings: list[dict],
    *,
    use_ontology: bool = True,
    policy: Policy | None = None,
    db_path: str | None = None,
    run_id: str = "batch0",
) -> RunResult:
    policy = policy or Policy()
    idx = extract.name_index(listings)
    store = Store(db_path) if db_path else None
    res = RunResult(use_ontology=use_ontology, policy=policy.as_dict())

    t0 = time.perf_counter()
    for rec in records:
        t1 = time.perf_counter()
        matches = extract.candidate_matches(rec, idx)

        if use_ontology:
            violations = schema.check(rec)
        else:
            violations = []
        decision = decide(rec, violations, policy)

        for v in decision.violations:
            res.by_constraint[v.constraint] += 1
            res.by_kind[v.kind] += 1

        res.counts["records"] += 1
        res.counts[decision.state] += 1
        if decision.admitted:
            res.counts["listing_matches_visible"] += len(matches)
            res.matches[rec.get("lei", "")] = matches
            if store:
                store.admit(rec, decision.state, matches, run_id)
        if store:
            store.record_decision(rec.get("lei", ""), decision.state, decision.reasons, run_id)

        res.decisions.append(decision)
        res.records.append(rec)
        res.per_record_ms.append((time.perf_counter() - t1) * 1000)

    res.elapsed_s = time.perf_counter() - t0
    if store:
        store.close()
    return res
