#!/usr/bin/env python3
"""Every number the case README and chapter 1 quote, recomputed from data/case/.

If a number in the book cannot be produced by this script, the number is wrong.

    python3 scripts/case-stats.py            # human readable
    python3 scripts/case-stats.py --json     # the same numbers, for the gate
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cbg import extract  # noqa: E402
from cbg.lei import normalize_name  # noqa: E402


def stats() -> dict:
    recs = extract.load_lease()
    listings = extract.load_listings()
    idx = extract.name_index(listings)

    def country(r: dict) -> str:
        return (r.get("legalAddress") or {}).get("country") or "?"

    lapsed = [r for r in recs if r.get("registrationStatus") == "LAPSED"]
    nonconf = [r for r in recs if r.get("conformityFlag") == "NON_CONFORMING"]
    empty_norm = [r for r in recs if not normalize_name(r.get("legalName", ""))]
    non_ascii = [r for r in recs if any(ord(c) > 127 for c in r.get("legalName", ""))]
    with_alias = [r for r in recs if r.get("otherNames")]

    matches = []
    for r in recs:
        ms = extract.candidate_matches(r, idx)
        if ms:
            legal_hit = normalize_name(r.get("legalName", "")) in {normalize_name(m["name"]) for m in ms}
            matches.append(
                {
                    "lei": r["lei"],
                    "legalName": r["legalName"],
                    "listedName": ms[0]["name"],
                    "program": ms[0]["program"],
                    "via": "legal name" if legal_hit else "alias",
                    "n_listings": len(ms),
                }
            )

    by_country_lapsed = collections.Counter(country(r) for r in lapsed)
    by_country = collections.Counter(country(r) for r in recs)

    return {
        "records": len(recs),
        "listings": len(listings),
        "distinct_listing_names": len({normalize_name(r["name"]) for r in listings}),
        "by_country": dict(sorted(by_country.items())),
        "lapsed": len(lapsed),
        "lapsed_by_country": dict(sorted(by_country_lapsed.items())),
        "nonconforming": len(nonconf),
        "nonconforming_and_lapsed": sum(1 for r in nonconf if r.get("registrationStatus") == "LAPSED"),
        "nonconforming_not_lapsed": sum(1 for r in nonconf if r.get("registrationStatus") != "LAPSED"),
        "lapsed_but_conforming": sum(1 for r in lapsed if r.get("conformityFlag") != "NON_CONFORMING"),
        "next_renewal_before_last_update": sum(
            1 for r in recs
            if r.get("nextRenewalDate") and r.get("lastUpdateDate") and r["nextRenewalDate"] < r["lastUpdateDate"]
        ),
        "records_with_alias": len(with_alias),
        "alias_rows": sum(len(r.get("otherNames") or []) for r in recs),
        "non_ascii_legal_names": len(non_ascii),
        "empty_after_normalisation": len(empty_norm),
        "empty_but_has_alias": sum(1 for r in empty_norm if r.get("otherNames")),
        "cross_source_matches": len(matches),
        "matches_via_alias": sum(1 for m in matches if m["via"] == "alias"),
        "matches_via_legal_name": sum(1 for m in matches if m["via"] == "legal name"),
        "matches": matches,
        "corroboration": dict(sorted(collections.Counter(r.get("corroborationLevel") for r in recs).items())),
        "category": dict(sorted(collections.Counter(r.get("category") for r in recs).items())),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    s = stats()
    if args.json:
        print(json.dumps(s, indent=2, ensure_ascii=False))
        return 0

    print(f"records {s['records']}  listings {s['listings']}  distinct listing names {s['distinct_listing_names']}")
    print(f"by country {s['by_country']}")
    print(f"registration LAPSED {s['lapsed']}  by country {s['lapsed_by_country']}")
    print(f"conformity NON_CONFORMING {s['nonconforming']} "
          f"(lapsed {s['nonconforming_and_lapsed']}, not lapsed {s['nonconforming_not_lapsed']}, "
          f"lapsed-but-conforming {s['lapsed_but_conforming']})")
    print(f"nextRenewalDate < lastUpdateDate {s['next_renewal_before_last_update']}")
    print(f"records with aliases {s['records_with_alias']} ({s['alias_rows']} rows); "
          f"non-ASCII legal names {s['non_ascii_legal_names']}")
    print(f"empty after normalisation {s['empty_after_normalisation']} "
          f"(of which with an alias {s['empty_but_has_alias']})")
    print(f"cross-source matches {s['cross_source_matches']} "
          f"(via alias {s['matches_via_alias']}, via legal name {s['matches_via_legal_name']})")
    print(f"corroboration {s['corroboration']}")
    print(f"category {s['category']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
