"""Extraction: from the two sources to candidate records with provenance.

Every field carries a source span of the form `data/case/lei.jsonl:17.legalName`,
which is the shape chapter 11 argues for: a committed fact without a span cannot
be checked by a human, so it does not count as extracted.

No model is involved in batch 0. The extraction is deterministic because the
experiment being run here is about the *constraint layer*, and adding a sampling
model would confound it. Chapter 11 adds the model and reuses this span format.
"""

from __future__ import annotations

import json
from pathlib import Path

from .lei import normalize_name

CASE = Path(__file__).resolve().parent.parent / "data" / "case"


def load_lease(case_dir: Path | None = None) -> list[dict]:
    """GLEIF slice -> records, each field tagged with its source span."""
    base = case_dir or CASE
    out: list[dict] = []
    with (base / "lei.jsonl").open(encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            raw = json.loads(line)
            span = f"{base.name}/lei.jsonl:{i}"
            rec = dict(raw)
            rec["spans"] = {k: f"{span}.{k}" for k in raw}
            rec["source"] = "gleif"
            out.append(rec)
    return out


def load_listings(case_dir: Path | None = None) -> list[dict]:
    base = case_dir or CASE
    out: list[dict] = []
    with (base / "sdn.jsonl").open(encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            raw = json.loads(line)
            raw["span"] = f"{base.name}/sdn.jsonl:{i}"
            out.append(raw)
    return out


def name_index(listings: list[dict]) -> dict[str, list[dict]]:
    idx: dict[str, list[dict]] = {}
    for row in listings:
        idx.setdefault(normalize_name(row["name"]), []).append(row)
    return idx


def candidate_matches(rec: dict, idx: dict[str, list[dict]]) -> list[dict]:
    """Name-only matching, both directions: the legal name and every alias.

    Naive on purpose - it is the baseline the entity-resolution chapter has to
    beat, and its two failure shapes are measured, not assumed:

      * a sub-fund matching the sanctioning of its umbrella fund (over-match)
      * the same company listed under a transliterated or abbreviated name that
        this normaliser does not collapse (under-match)
    """
    names = [rec.get("legalName", "")] + [n["name"] for n in rec.get("otherNames") or []]
    hits: dict[str, dict] = {}
    for name in names:
        for row in idx.get(normalize_name(name), []):
            hits[row["span"]] = row
    return list(hits.values())
