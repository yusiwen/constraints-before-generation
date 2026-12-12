"""The ontology, written as data rather than prose.

Classes, relations and five constraints. A constraint is a function from a
candidate record to zero or more violations; it never mutates, never repairs,
and never guesses. Repair is a policy decision and lives in `validate.py`, so
that the book can price the three strategies separately.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .lei import lei_checksum_ok

ISO3166 = {
    "AD","AE","AF","AG","AI","AL","AM","AO","AR","AT","AU","AW","AX","AZ","BA","BB","BD","BE","BF","BG",
    "BH","BI","BJ","BL","BM","BN","BO","BQ","BR","BS","BT","BV","BW","BY","BZ","CA","CC","CD","CF","CG",
    "CH","CI","CK","CL","CM","CN","CO","CR","CU","CV","CW","CX","CY","CZ","DE","DJ","DK","DM","DO","DZ",
    "EC","EE","EG","EH","ER","ES","ET","FI","FJ","FK","FM","FO","FR","GA","GB","GD","GE","GF","GG","GH",
    "GI","GL","GM","GN","GP","GQ","GR","GS","GT","GU","GW","GY","HK","HM","HN","HR","HT","HU","ID","IE",
    "IL","IM","IN","IO","IQ","IR","IS","IT","JE","JM","JO","JP","KE","KG","KH","KI","KM","KN","KP","KR",
    "KW","KY","KZ","LA","LB","LC","LI","LK","LR","LS","LT","LU","LV","LY","MA","MC","MD","ME","MF","MG",
    "MH","MK","ML","MM","MN","MO","MP","MQ","MR","MS","MT","MU","MV","MW","MX","MY","MZ","NA","NC","NE",
    "NF","NG","NI","NL","NO","NP","NR","NU","NZ","OM","PA","PE","PF","PG","PH","PK","PL","PM","PN","PR",
    "PS","PT","PW","PY","QA","RE","RO","RS","RU","RW","SA","SB","SC","SD","SE","SG","SH","SI","SJ","SK",
    "SL","SM","SN","SO","SR","SS","ST","SV","SX","SY","SZ","TC","TD","TF","TG","TH","TJ","TK","TL","TM",
    "TN","TO","TR","TT","TV","TW","TZ","UA","UG","UM","US","UY","UZ","VA","VC","VE","VG","VI","VN","VU",
    "WF","WS","YE","YT","ZA","ZM","ZW",
}

ENTITY_STATUS = {"ACTIVE", "INACTIVE"}
REGISTRATION_STATUS = {"ISSUED", "LAPSED", "MERGED", "RETIRED", "ANNULLED", "PENDING_ARCHIVAL", "PENDING_TRANSFER"}

# Five kinds, one constraint each. The kind matters more than the count: it is
# what tells a reader which class of failure they are buying protection against.
CONSTRAINT_KINDS = ("type", "cardinality", "range", "temporal", "cross-field")


@dataclass
class Violation:
    constraint: str
    kind: str
    severity: str      # "error" -> may refuse, "warn" -> mark uncertain
    field: str
    detail: str


@dataclass
class Constraint:
    id: str
    kind: str
    severity: str
    description: str
    check: Callable[[dict], list[Violation]] = field(repr=False)


def _v(c: "Constraint", field: str, detail: str) -> Violation:
    return Violation(c.id, c.kind, c.severity, field, detail)


def c1_type_lei(r: dict) -> list[Violation]:
    """C1 (type): an LEI is not a free string - ISO 17442 fixes both shape and check digits."""
    out = []
    if not lei_checksum_ok(r.get("lei", "")):
        out.append(_v(C1, "lei", f"not a valid ISO 17442 LEI: {r.get('lei')!r}"))
    return out


def c2_cardinality_legal_name(r: dict) -> list[Violation]:
    """C2 (cardinality): exactly one legal name. Aliases are a different relation."""
    out = []
    if not (r.get("legalName") or "").strip():
        out.append(_v(C2, "legalName", "legal name is empty"))
    return out


def c3_range_entity_status(r: dict) -> list[Violation]:
    """C3 (range): status is a closed set, not a string that merely looks plausible."""
    out = []
    if r.get("entityStatus") not in ENTITY_STATUS:
        out.append(_v(C3, "entityStatus", f"{r.get('entityStatus')!r} not in {sorted(ENTITY_STATUS)}"))
    if r.get("registrationStatus") not in REGISTRATION_STATUS:
        out.append(_v(C3, "registrationStatus", f"{r.get('registrationStatus')!r} not in {sorted(REGISTRATION_STATUS)}"))
    for f in ("legalAddress", "headquartersAddress"):
        country = (r.get(f) or {}).get("country")
        if country is not None and country not in ISO3166:
            out.append(_v(C3, f"{f}.country", f"{country!r} is not an ISO 3166-1 alpha-2 code"))
    return out


def c4_temporal_order(r: dict) -> list[Violation]:
    """C4 (temporal): registration cannot be updated before it was created."""
    out = []
    init, last = r.get("initialRegistrationDate"), r.get("lastUpdateDate")
    if init and last and last < init:
        out.append(_v(C4, "lastUpdateDate", f"lastUpdateDate {last} precedes initialRegistrationDate {init}"))
    return out


def c5_cross_field_status(r: dict) -> list[Violation]:
    """C5 (cross-field): the two status fields are not independent.

    An entity GLEIF reports as ACTIVE with a LAPSED registration is a real
    combination in the slice, not a synthetic one - the LEI exists, the entity
    still trades, but the registration was not renewed. Whether that is an error
    or a fact is exactly the judgement the book asks the reader to make; the
    constraint records it as a warning rather than a refusal.
    """
    out = []
    if r.get("entityStatus") == "ACTIVE" and r.get("registrationStatus") == "LAPSED":
        out.append(_v(C5, "registrationStatus", "entity ACTIVE but registration LAPSED"))
    if r.get("entityStatus") == "INACTIVE" and r.get("registrationStatus") == "ISSUED":
        out.append(_v(C5, "registrationStatus", "entity INACTIVE but registration ISSUED"))
    return out


C1 = Constraint("C1", "type", "error", "LEI must satisfy ISO 17442 shape and check digits", c1_type_lei)
C2 = Constraint("C2", "cardinality", "error", "every entity has exactly one legal name", c2_cardinality_legal_name)
C3 = Constraint("C3", "range", "error", "status values and country codes come from closed sets", c3_range_entity_status)
C4 = Constraint("C4", "temporal", "warn", "registration dates are ordered", c4_temporal_order)
C5 = Constraint("C5", "cross-field", "warn", "entity status and registration status do not contradict", c5_cross_field_status)

CONSTRAINTS = [C1, C2, C3, C4, C5]
BY_ID = {c.id: c for c in CONSTRAINTS}


def check(record: dict, only: tuple[str, ...] | None = None) -> list[Violation]:
    out: list[Violation] = []
    for c in CONSTRAINTS:
        if only and c.id not in only:
            continue
        out.extend(c.check(record))
    return out
