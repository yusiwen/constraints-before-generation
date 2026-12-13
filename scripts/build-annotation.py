#!/usr/bin/env python3
"""Build the annotation packet: 60 candidate pairs, no labels, no scores.

Design rules this script obeys (they are the reason it is a script and not a
hand-written file):

  * The packet contains names, aliases, countries and identifiers. It does **not**
    contain a similarity score, a model prediction, or the pair's provenance
    ("this came from the exact-match bucket") - any of those would cue the
    annotator toward the answer the matcher already believes.
  * The pool is a union of three independent sources plus a hard-negative slice,
    so it can physically contain pairs the matcher ranks badly:
        exact     both sides normalise to the same string
        token     high token overlap, not exact
        internal  GLEIF vs GLEIF, alias against another entity's legal name
        negative  same rare token, different country, expected to be unrelated
  * The draw is seeded and stratified, so the same 60 pairs come back.

    python3 scripts/build-annotation.py            # write annotation/packet.jsonl
    python3 scripts/build-annotation.py --peek 5   # print the first few items
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cbg import extract  # noqa: E402
from cbg.lei import normalize_name  # noqa: E402

OUT = ROOT / "annotation"
# Repo-relative, fetched by scripts/fetch-case.py --alt-only. Any absolute path here
# would make the packet depend on one machine's cache directory.
OFAC_ALT = Path(os.environ.get("CBG_ALT_CSV", ROOT / "data" / "case" / "alt.csv"))
SEED_ROTATION = 3  # any fixed constant; the draw must be reproducible, not random-feeling

PER_BUCKET = {"exact": 15, "token": 15, "internal": 15, "negative": 15}

STOP = {"the", "of", "and", "for", "co", "company", "limited", "llc", "ltd", "inc", "plc", "ag", "sa", "nv", "bv"}


def tokens(name: str) -> set[str]:
    return {t for t in normalize_name(name).split() if t not in STOP and len(t) > 2}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_alt() -> dict[str, list[str]]:
    """OFAC alternate identities, keyed by entNum. Name data only: the packet
    deliberately gives both sides the same *kind* of evidence (names, not
    addresses), so a pair cannot be decided by information the matcher lacks."""
    out: dict[str, list[str]] = collections.defaultdict(list)
    if not OFAC_ALT.is_file():
        raise SystemExit(
            f"build-annotation: {OFAC_ALT} is missing.\n"
            "  the packet pairs GLEIF aliases against OFAC alternate identities, which lives\n"
            "  in ALT.CSV. Fetch it with:  python3 scripts/fetch-case.py --alt-only"
        )
    import csv

    for row in csv.reader(OFAC_ALT.open(encoding="utf-8", errors="replace")):
        if len(row) >= 4 and row[3].strip() not in ("", "-0-"):
            out[row[0].strip()].append(row[3].strip())
    return out


def gleif_side(r: dict) -> dict:
    return {
        "kind": "gleif",
        "lei": r["lei"],
        "name": r["legalName"],
        "aliases": [n["name"] for n in r.get("otherNames") or []],
        "aliasTypes": [n["type"] for n in r.get("otherNames") or []],
        "country": (r.get("legalAddress") or {}).get("country"),
        "registeredAs": r.get("registeredAs"),
        "jurisdiction": r.get("jurisdiction"),
        "legalForm": r.get("legalForm"),
        "entityStatus": r.get("entityStatus"),
    }


def ofac_side(entry: dict, alt: dict[str, list[str]]) -> dict:
    """Addresses travel with the pair on purpose.

    GLEIF carries a country and a registered address; OFAC carries the addresses
    it knows about for the entry. Without them the pair is often undecidable, and
    an undecidable gold set measures nothing. They are *evidence for the
    annotator*, not an input the name-only matcher gets - chapter 8 uses that gap
    as the whole point of its ablation.
    """
    addrs = entry.get("addresses") or []
    return {
        "kind": "ofac",
        "name": entry["name"],
        "aliases": alt.get(entry["entNum"], []),
        "entNum": entry["entNum"],
        "type": entry["type"],
        "program": entry["program"],
        "countries": entry.get("countries") or [],
        "addresses": [", ".join(a["lines"]) if a["lines"] else "" for a in addrs][:3],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--peek", type=int, default=0)
    ap.add_argument("--check", action="store_true", help="verify the committed packet has no leakage")
    args = ap.parse_args()

    if args.check:
        return check()

    recs = extract.load_lease()
    listings = extract.load_listings()
    alt = load_alt()

    # ---- bucket 1: exact normalised match (either side's alias may carry it)
    exact: list[dict] = []
    for r in recs:
        for m in extract.candidate_matches(r, extract.name_index(listings)):
            exact.append({"bucket": "exact", "gleif": gleif_side(r), "ofac": ofac_side(m, alt)})

    # ---- bucket 2 + 4: token overlap over the whole cross product, split by
    # whether the two sides share a country-shaped clue. OFAC carries no country
    # in this export, so "negative" is defined by *no shared rare token at all
    # beyond one generic word* - documented in CODEBOOK, not hidden.
    listing_tokens = [(m, tokens(m["name"])) for m in listings]
    token_pairs: list[tuple[float, dict]] = []
    for r in recs:
        rt = tokens(r["legalName"])
        best = []
        for m, mt in listing_tokens:
            j = jaccard(rt, mt)
            if j >= 0.34:
                best.append((j, m))
        best.sort(key=lambda x: -x[0])
        for j, m in best[:3]:
            hit = any(x["gleif"]["lei"] == r["lei"] and x["ofac"]["entNum"] == m["entNum"] for x in exact)
            if not hit:
                token_pairs.append((j, {"bucket": "token", "gleif": gleif_side(r), "ofac": ofac_side(m, alt)}))
    token_pairs.sort(key=lambda x: -x[0])

    # ---- bucket 3: GLEIF vs GLEIF, alias against another entity's legal name
    internal: list[dict] = []
    by_token: dict[str, list[dict]] = collections.defaultdict(list)
    for r in recs:
        for t in tokens(r["legalName"]):
            by_token[t].append(r)
    seen = set()
    for r in recs:
        # (a) this entity's alias against another entity's legal name: renames,
        #     umbrella vs sub-fund, and the two-name filings
        for alias in r.get("otherNames") or []:
            at = tokens(alias["name"])
            if not at:
                continue
            for o in [c for t in at for c in by_token.get(t, [])]:
                if o["lei"] == r["lei"]:
                    continue
                key = (r["lei"], o["lei"])
                if key in seen:
                    continue
                if jaccard(at, tokens(o["legalName"])) >= 0.34:
                    seen.add(key)
                    internal.append({"bucket": "internal", "gleif": gleif_side(r), "ofac": gleif_side(o)})
        # (b) legal name against legal name of a *different* LEI: GLEIF does not
        #     guarantee one LEI per legal entity, so real duplicates exist
        for o in [c for t in tokens(r["legalName"]) for c in by_token.get(t, [])]:
            if o["lei"] <= r["lei"]:
                continue
            key = (r["lei"], o["lei"])
            if key in seen:
                continue
            if jaccard(tokens(r["legalName"]), tokens(o["legalName"])) >= 0.5:
                seen.add(key)
                internal.append({"bucket": "internal", "gleif": gleif_side(r), "ofac": gleif_side(o)})

    # ---- negatives: pairs sharing exactly one distinctive token and nothing
    # else. These are the false positives a bag-of-words matcher produces, and
    # without them the set measures recall only.
    neg_pool: list[dict] = []
    for r in recs:
        rt = tokens(r["legalName"])
        if len(rt) < 2:
            continue
        for m, mt in listing_tokens:
            if len(rt & mt) == 1 and jaccard(rt, mt) < 0.34 and len(mt) >= 2:
                neg_pool.append({"bucket": "negative", "gleif": gleif_side(r), "ofac": ofac_side(m, alt)})

    pools = {
        "exact": exact,
        "token": [p for _, p in token_pairs],
        "internal": internal,
        "negative": neg_pool,
    }
    print("pool sizes:", {k: len(v) for k, v in pools.items()})

    # Quotas, then backfill from whatever is left over. A pool smaller than its
    # quota must not shrink the set: the shortfall comes from the pools that
    # still have unused items, in bucket order, so the mixture stays as varied as
    # the data allows instead of collapsing to "whatever had 15 items".
    picks: list[dict] = []
    leftover: list[dict] = []
    for bucket, pool in pools.items():
        take = _draw(pool, PER_BUCKET[bucket], bucket)
        picks += take
        leftover += [p for p in pool if p not in take]

    for p in leftover:
        if len(picks) >= 60:
            break
        picks.append(p)
    if len(picks) != 60:
        raise AssertionError(f"expected 60 pairs, built {len(picks)}")

    # ids are assigned once, after the pool is final; the bucket name is not
    # written into the packet
    packet = [{"id": f"P{i:02d}", "left": p["gleif"], "right": p["ofac"]} for i, p in enumerate(picks, start=1)]

    pair_keys = {(json.dumps(p["left"], sort_keys=True), json.dumps(p["right"], sort_keys=True)) for p in packet}
    if len(pair_keys) != 60:
        raise AssertionError("duplicate pairs in the packet")

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "packet.jsonl").open("w", encoding="utf-8") as fh:
        for p in packet:
            fh.write(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n")

    (OUT / "packet-buckets.json").write_text(
        json.dumps(
            {
                "note": "kept out of packet.jsonl on purpose: the bucket is the matcher's opinion",
                "buckets": dict(sorted(collections.Counter(p["bucket"] for p in picks).items())),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print(f"wrote {len(packet)} pairs to annotation/packet.jsonl")

    if args.peek:
        for p in packet[: args.peek]:
            a, b = p["left"], p["right"]
            print(f"\n{p['id']}")
            print(f"  L {a['name']}  [{a.get('country')}] aliases={a.get('aliases')}")
            print(f"  R {b['name']}  program={b.get('program')} aliases={b.get('aliases')}")
    return 0


def load_packet() -> list[dict]:
    return [json.loads(line) for line in (OUT / "packet.jsonl").open(encoding="utf-8")]


def check() -> int:
    """The packet is the item set. If a label, a similarity score or a bucket name
    ever appears in it, the round stops measuring the rubric and starts measuring
    how suggestible the annotator is - so this is a gate, not a convention."""
    packet = load_packet()
    problems = []
    if len(packet) != 60:
        problems.append(f"{len(packet)} items, expected 60")
    allowed_top = {"id", "left", "right"}
    allowed_side = {
        "kind", "lei", "name", "aliases", "aliasTypes", "country", "registeredAs",
        "jurisdiction", "legalForm", "entityStatus", "entNum", "type", "program",
        "countries", "addresses",
    }
    for item in packet:
        extra = set(item) - allowed_top
        if extra:
            problems.append(f"{item.get('id')}: unexpected keys {sorted(extra)}")
        for side in ("left", "right"):
            extra = set(item.get(side, {})) - allowed_side
            if extra:
                problems.append(f"{item.get('id')}.{side}: unexpected keys {sorted(extra)}")
    # Key-shaped probes only: a value may legitimately be "SCORE PRIORITY PRIME",
    # so a bare substring search reports a company name as a leak.
    blob = json.dumps(packet, ensure_ascii=False).lower()
    for needle in ('"label":', '"similarity":', '"score":', '"rater":', '"bucket":', '"gold":', '"truth":'):
        if needle in blob:
            problems.append(f"packet contains a {needle[:-1]} key")
    if problems:
        for x in problems:
            print(f"[FAIL] {x}")
        return 1
    print(f"build-annotation --check: 60 pairs, no labels, no scores, no buckets")
    return 0


def _draw(pool: list[dict], n: int, bucket: str) -> list[dict]:
    """Deterministic spread over the pool: take every k-th item so the sample is
    not just the matcher's top scores, which would make the set easier than
    production."""
    if not pool:
        return []
    if len(pool) <= n:
        return pool
    step = max(1, len(pool) // n)
    picked = pool[::step][:n]
    if len(picked) < n:
        picked += [p for p in pool if p not in picked][: n - len(picked)]
    return picked


if __name__ == "__main__":
    sys.exit(main())
