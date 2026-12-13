#!/usr/bin/env python3
"""Fetch and normalise the running case slice, and write its manifest.

Two public sources, both of which can be redistributed:

  GLEIF   Legal Entity Identifier reference data, CC0 1.0 (LEI Data Terms of Use
          II.3: "The data available through the Access Service are provided under
          the CC0 licence"). Accessed only through api.gleif.org, which is what
          the ToU requires; nothing here scrapes or bypasses the service.
  OFAC    SDN list, published by the U.S. Treasury. A work of the U.S. federal
          government, not subject to domestic copyright.

The slice is committed to the repository so readers can rebuild every number in
the book without network access. Re-running this script re-downloads and rewrites
both the JSONL and the manifest; a changed golden-copy date is a new slice, not a
drift, and the book's numbers are tied to the date in the manifest.

    python3 scripts/fetch-case.py             # refresh data/case/
    python3 scripts/fetch-case.py --check     # verify committed files against manifest
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "case"

# Four jurisdictions, 100 records each. One page of 400 US funds was tried first
# and produced zero cross-source matches and almost no alias variety, which made
# the interesting half of the case vacuous. The four chosen for what they stress:
#   CN  Chinese legal names next to their Latin transliterations
#   DE  GmbH / AG suffixes, and names that are also English words
#   GB  funds and holdings, where an umbrella and a sub-fund share a prefix
#   RU  Cyrillic names, where any Latin-only normaliser silently matches nothing
GLEIF_PAGE = (
    "https://api.gleif.org/api/v1/lei-records"
    "?page%5Bsize%5D=100&page%5Bnumber%5D=1"
    "&filter%5Bentity.status%5D=ACTIVE"
    "&filter%5Bentity.legalAddress.country%5D={country}&sort=lei"
)
GLEIF_COUNTRIES = ("CN", "DE", "GB", "RU")
OFAC_CSV = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.CSV"
# The address file is what makes a cross-source pair decidable at all: with names
# alone, "is this the same company" is unanswerable for most pairs, and a gold set
# built on names alone would only measure the matcher against itself.
OFAC_ADD = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/ADD.CSV"
# The alternate-identity file is what the annotation packet pairs on: an entity that
# is listed under a second spelling is the only place a public source states "these
# two names are one organisation". Kept as the verbatim export.
OFAC_ALT = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/ALT.CSV"

UA = "cbg-book/0.1 (book research; contact: repository owner)"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def trim_lei(rec: dict) -> dict:
    """Keep only the fields the case uses. Trimming is deliberate: the book's
    claims must be checkable against exactly the fields shown in the appendix."""
    a = rec["attributes"]
    e = a["entity"]
    reg = a["registration"]

    def addr(x: dict | None) -> dict | None:
        if not x:
            return None
        return {
            "lines": x.get("addressLines") or [],
            "city": x.get("city"),
            "region": x.get("region"),
            "country": x.get("country"),
            "postalCode": x.get("postalCode"),
        }

    return {
        "lei": a["lei"],
        "legalName": e["legalName"]["name"],
        "legalNameLang": e["legalName"].get("language"),
        "otherNames": [
            {"name": n["name"], "type": n["type"], "lang": n.get("language")}
            for n in e.get("otherNames") or []
        ],
        "legalAddress": addr(e.get("legalAddress")),
        "headquartersAddress": addr(e.get("headquartersAddress")),
        "jurisdiction": e.get("jurisdiction"),
        "category": e.get("category"),
        "legalForm": (e.get("legalForm") or {}).get("other"),
        "registeredAs": e.get("registeredAs"),
        "entityStatus": e.get("status"),
        "creationDate": e.get("creationDate"),
        "initialRegistrationDate": reg.get("initialRegistrationDate"),
        "lastUpdateDate": reg.get("lastUpdateDate"),
        "nextRenewalDate": reg.get("nextRenewalDate"),
        "registrationStatus": reg.get("status"),
        "corroborationLevel": reg.get("corroborationLevel"),
        "conformityFlag": a.get("conformityFlag"),
    }


def fetch_gleif() -> tuple[list[dict], list[str]]:
    rows: list[dict] = []
    publish: list[str] = []
    for country in GLEIF_COUNTRIES:
        raw = get(GLEIF_PAGE.format(country=country))
        doc = json.loads(raw)
        publish.append(doc["meta"]["goldenCopy"]["publishDate"])
        rows.extend(trim_lei(r) for r in doc["data"])
    return rows, publish


def fetch_ofac_addresses() -> dict[str, list[dict]]:
    """ADD.CSV: entNum, address number, address, city/postal, country, remarks."""
    raw = get(OFAC_ADD).decode("utf-8", "replace")
    out: dict[str, list[dict]] = {}
    for row in csv.reader(io.StringIO(raw)):
        if len(row) < 5:
            continue
        ent = row[0].strip()

        def clean(v: str) -> str | None:
            v = v.strip()
            return None if v in ("", "-0-") else v

        addr = {"lines": [x for x in (clean(row[2]), clean(row[3])) if x], "country": clean(row[4])}
        if addr["lines"] or addr["country"]:
            out.setdefault(ent, []).append(addr)
    return out


def fetch_ofac() -> list[dict]:
    """SDN.CSV is the classic fixed-column export: name, type, program, title, and
    the rest per entry. Names come from here; addresses are joined in from ADD.CSV
    and kept, because a name-only pair is undecidable far more often than not."""
    raw = get(OFAC_CSV).decode("utf-8", "replace")
    addresses = fetch_ofac_addresses()
    out: list[dict] = []
    for row in csv.reader(io.StringIO(raw)):
        if len(row) < 4:
            continue
        ent_num, name, sdn_type, program = row[0], row[1], row[2], row[3]
        if not name or name.strip() == "-0-":
            continue
        ent = ent_num.strip()
        out.append(
            {
                "entNum": ent,
                "name": name.strip(),
                "type": sdn_type.strip(),
                "program": program.strip(),
                "addresses": addresses.get(ent, [])[:5],
                "countries": sorted({a["country"] for a in addresses.get(ent, []) if a.get("country")}),
            }
        )
    return out


def write_alt() -> dict:
    """ALT.CSV verbatim, plus the count. The packet builder parses it itself; this
    side only guarantees the bytes are the ones the manifest names."""
    raw = get(OFAC_ALT)
    path = OUT / "alt.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    rows = sum(1 for _ in csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))
    return {
        "sha256": sha256(raw),
        "rows": rows,
        "source": OFAC_ALT,
        "license": "US Government work, public domain",
        "note": "alternate identities (entNum, altNum, type, name); consumed by build-annotation.py",
    }


def write_jsonl(path: Path, rows: list[dict]) -> str:
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    data = body.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return sha256(data)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify committed files against the manifest")
    ap.add_argument(
        "--alt-only",
        action="store_true",
        help="refresh only data/case/alt.csv and its manifest entry, leaving the sampled slices untouched",
    )
    args = ap.parse_args()

    manifest_path = OUT / "manifest.json"

    if args.check:
        if not manifest_path.is_file():
            print("fetch-case: data/case/manifest.json is missing")
            return 1
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        bad = 0
        for name, meta in man["files"].items():
            p = OUT / name
            if not p.is_file():
                print(f"missing: {name}")
                bad += 1
                continue
            if sha256(p.read_bytes()) != meta["sha256"]:
                print(f"sha256 mismatch: {name}")
                bad += 1
        print("fetch-case --check: ok" if not bad else f"fetch-case --check: {bad} problem(s)")
        return 0 if not bad else 1

    if args.alt_only:
        # Re-fetching GLEIF would move the sample under the chapters' feet; the
        # alternate-identity file is the one artefact that can be refreshed alone.
        if not manifest_path.is_file():
            print("fetch-case: data/case/manifest.json is missing; run a full fetch first")
            return 1
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        meta = write_alt()
        man["files"]["alt.csv"] = meta
        manifest_path.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"alt.csv    {meta['rows']} rows (manifest updated, sampled slices untouched)")
        return 0

    lei, publish = fetch_gleif()
    sdn = fetch_ofac()

    files = {
        "lei.jsonl": {
            "sha256": write_jsonl(OUT / "lei.jsonl", lei),
            "rows": len(lei),
            "source": GLEIF_PAGE.format(country="|".join(GLEIF_COUNTRIES)),
            "license": "CC0 1.0",
        },
        "sdn.jsonl": {
            "sha256": write_jsonl(OUT / "sdn.jsonl", sdn),
            "rows": len(sdn),
            "source": OFAC_CSV + " + " + OFAC_ADD,
            "license": "US Government work, public domain",
        },
    }

    manifest = {
        "case": "supplier master data + sanctions listing",
        "gleifGoldenCopyPublishDate": sorted(set(publish)),
        "fetchedAt": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {
            "gleif": {
                "url": "https://api.gleif.org/api/v1/lei-records",
                "license": "CC0 1.0",
                "licenseSource": "https://www.gleif.org/en/meta/lei-data-terms-of-use (II.3)",
                "note": "LEI reference data; accessed through the documented Access Service only",
            },
            "ofac": {
                "url": OFAC_CSV,
                "urls": [OFAC_CSV, OFAC_ADD],
                "license": "public domain (US government work)",
                "note": "SDN names + ADD addresses; still no LEI and no registration number",
            },
        },
        "fieldsDropped": [
            "BIC/MIC/OCID/QCC/GEM/permid/openSupplyHub/spglobal cross-reference ids",
            "transliteratedOtherNames",
            "otherAddresses, eventGroups, successorEntity",
            "OFAC vessel columns and remarks (not used by any arm)",
        "OFAC DOB/title columns (the case has no person records on the GLEIF side)",
        ],
        "knownDefects": [
            "OFAC has no LEI and no registration number; the join can rest on name, country and address, never on an identifier",
            "GLEIF does not guarantee one LEI per legal entity",
            "registration.status LAPSED coexists with entity.status ACTIVE in the slice",
            "no sanctions/adverse-media field exists in GLEIF; the two sources must be joined by name",
        ],
        "files": files,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"lei.jsonl  {files['lei.jsonl']['rows']} records")
    print(f"sdn.jsonl  {files['sdn.jsonl']['rows']} records")
    print(f"golden copy publish date: {manifest['gleifGoldenCopyPublishDate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
