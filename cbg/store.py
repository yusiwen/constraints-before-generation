"""The store: one table per class, and a decisions table that is the audit trail.

Refusals are rows, not log lines. A refusal you cannot query is a refusal you
cannot defend when someone asks why a supplier is missing from the report.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS entity (
  lei TEXT,
  legal_name TEXT,
  entity_status TEXT,
  registration_status TEXT,
  initial_registration TEXT,
  last_update TEXT,
  next_renewal TEXT,
  jurisdiction TEXT,
  country TEXT,
  state TEXT,             -- admitted | admitted_uncertain
  run TEXT
);
CREATE TABLE IF NOT EXISTS name (
  lei TEXT, name TEXT, name_type TEXT, run TEXT
);
CREATE TABLE IF NOT EXISTS listing_match (
  lei TEXT, ent_num TEXT, listing_name TEXT, normalized TEXT, run TEXT
);
CREATE TABLE IF NOT EXISTS decision (
  lei TEXT, state TEXT, reasons TEXT, run TEXT
);
CREATE INDEX IF NOT EXISTS entity_lei ON entity(lei);
CREATE INDEX IF NOT EXISTS decision_lei ON decision(lei);
"""


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.commit()
        self.db.close()

    def admit(self, rec: dict, state: str, matches: list[dict], run: str) -> None:
        self.db.execute(
            "INSERT INTO entity VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                rec.get("lei"),
                rec.get("legalName"),
                rec.get("entityStatus"),
                rec.get("registrationStatus"),
                rec.get("initialRegistrationDate"),
                rec.get("lastUpdateDate"),
                rec.get("nextRenewalDate"),
                rec.get("jurisdiction"),
                (rec.get("legalAddress") or {}).get("country"),
                state,
                run,
            ),
        )
        for n in rec.get("otherNames") or []:
            self.db.execute("INSERT INTO name VALUES (?,?,?,?)", (rec.get("lei"), n["name"], n["type"], run))
        for m in matches:
            self.db.execute(
                "INSERT INTO listing_match VALUES (?,?,?,?,?)",
                (rec.get("lei"), m["entNum"], m["name"], m.get("normalized", ""), run),
            )

    def record_decision(self, lei: str, state: str, reasons: list[str], run: str) -> None:
        self.db.execute("INSERT INTO decision VALUES (?,?,?,?)", (lei, state, "; ".join(reasons), run))

    def counts(self, run: str) -> dict:
        q = lambda sql: self.db.execute(sql, (run,)).fetchone()[0]  # noqa: E731
        return {
            "entities": q("SELECT COUNT(*) FROM entity WHERE run=?"),
            "uncertain": q("SELECT COUNT(*) FROM entity WHERE run=? AND state='admitted_uncertain'"),
            "listing_matches": q("SELECT COUNT(*) FROM listing_match WHERE run=?"),
            "refused": q("SELECT COUNT(*) FROM decision WHERE run=? AND state='refused'"),
            "dropped": q("SELECT COUNT(*) FROM decision WHERE run=? AND state='dropped'"),
        }
