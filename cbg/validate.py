"""What happens after a constraint fires - the part most systems get wrong.

Three strategies, priced separately, because they are not interchangeable:

  refuse          the record never enters the store; the query surface stays
                  clean and the refusal itself becomes audit data
  drop            the record disappears silently; cheapest to build, and it is
                  how a system quietly stops answering about a whole customer
  mark_uncertain  the record enters flagged; keeps recall, pushes the judgement
                  to the consumer, and requires every consumer to honour the flag

`--without-ontology` is the ablation arm: no constraints run at all, so every
record is admitted. It exists so the book can measure what the layer buys rather
than assert it.
"""

from __future__ import annotations

from dataclasses import dataclass

from .schema import Violation


@dataclass
class Policy:
    on_error: str = "refuse"
    on_warn: str = "mark_uncertain"

    def __post_init__(self) -> None:
        for field in ("on_error", "on_warn"):
            v = getattr(self, field)
            if v not in ("refuse", "drop", "mark_uncertain", "accept"):
                raise ValueError(f"{field}={v!r} is not a strategy")

    def as_dict(self) -> dict:
        return {"on_error": self.on_error, "on_warn": self.on_warn}


@dataclass
class Decision:
    admitted: bool
    state: str               # "admitted" | "admitted_uncertain" | "refused" | "dropped"
    violations: list[Violation]

    @property
    def reasons(self) -> list[str]:
        return [f"{v.constraint}:{v.field}:{v.detail}" for v in self.violations]


def decide(record: dict, violations: list[Violation], policy: Policy) -> Decision:
    errors = [v for v in violations if v.severity == "error"]
    warns = [v for v in violations if v.severity == "warn"]

    if errors:
        strategy = policy.on_error
        if strategy == "accept":
            return Decision(True, "admitted_uncertain" if warns else "admitted", violations)
        return Decision(False, "refused" if strategy == "refuse" else "dropped", violations)

    if warns:
        strategy = policy.on_warn
        if strategy == "accept":
            return Decision(True, "admitted", violations)
        if strategy in ("refuse", "drop"):
            return Decision(False, "refused" if strategy == "refuse" else "dropped", violations)
        return Decision(True, "admitted_uncertain", violations)

    return Decision(True, "admitted", violations)
