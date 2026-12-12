"""LEI and name handling.

The LEI check digits are ISO 17442 mod-97-10: letters map to 10..35, the whole
string is followed by "00", and the result modulo 97 must be 1. This is the one
constraint in the book that a regex cannot express and a validator can, which is
why it opens the constraint chapter.
"""

from __future__ import annotations

import re
import unicodedata

LEI_SHAPE = re.compile(r"^[A-Z0-9]{20}$")


def lei_checksum_ok(lei: str) -> bool:
    """ISO 17442 mod-97-10: letters become 10..35, the whole 20-character string
    must be congruent to 1 modulo 97.

    Note what is *not* here: the IBAN-style rotation (move the first four
    characters to the end). That is the version most people reach for, and it
    rejects every valid LEI - the batch-0 run refused 400 of 400 records on it,
    which is indistinguishable from "the data is all bad". The check that looks
    stricter is the one that is wrong.
    """
    if not isinstance(lei, str) or not LEI_SHAPE.match(lei):
        return False
    digits = "".join(str(ord(c) - 55) if c.isalpha() else c for c in lei)
    return int(digits) % 97 == 1


def normalize_name(name: str) -> str:
    """Deliberately naive: NFKC, casefold, strip punctuation and legal suffixes.

    Naive on purpose. Chapter 8 shows this function is where level confusion
    starts: "Fidelity Advisor Series I - X Fund" and "Fidelity Advisor Leveraged
    Company Stock Fund" normalise to different strings although one is the
    umbrella and the other the sub-fund, while "ACME CO., LTD." and
    "Acme Co Ltd" normalise to the same string although they may be two
    different companies in two jurisdictions.
    """
    s = unicodedata.normalize("NFKC", name).casefold()
    s = s.replace("&", " and ")
    s = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s)
    s = re.sub(r"\b(co|company|corp|corporation|inc|incorporated|ltd|limited|llc|plc|gmbh|ag|sa|nv|bv|oy|ab|as|spa|srl|kk|pte|pty|holdings?)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


LEGAL_FORMS = (
    r"\b(co|company|corp|corporation|inc|incorporated|ltd|limited|llc|plc|gmbh|ag|sa|sarl|nv|bv|oy|ab|"
    r"as|spa|srl|kk|pte|pty|holdings?|group|ug|kg|ohg|gbr|e\.?v|se)\b"
)
CYR_FORMS = (
    r"\b(ооо|оао|зао|пао|ао|мкооо|мкао|общество|ограниченной|ответственностью|публичное|акционерное|"
    r"корпорация|международная|компания|непубличное|закрытое|открытое)\b"
)
CN_FORMS = r"(有限责任公司|股份有限公司|有限公司|公司|集团)"


def normalize_v2(name: str) -> str:
    """Second-generation normaliser: keeps every script and folds accents.

    `normalize_name` above is kept unchanged on purpose. It is the baseline the
    batch-0 numbers were measured with, and it has two defects that the book
    reports rather than hides: it drops every Cyrillic character (91 of 400 names
    become the empty string) and it splits accented Latin words, so
    "Einhaeuser" loses its umlaut and "Vermoegens-Verwaltung" becomes two tokens.
    v2 fixes both; the delta between them is a measurement, not a cleanup.
    """
    s = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.casefold().replace("&", " and ")
    s = re.sub(r"[^0-9a-z\u00c0-\u024f\u0400-\u04ff\u4e00-\u9fff]+", " ", s)
    s = re.sub(LEGAL_FORMS, " ", s)
    s = re.sub(CYR_FORMS, " ", s)
    s = re.sub(CN_FORMS, " ", s)
    return re.sub(r"\s+", " ", s).strip()


def normalize_v3(name: str) -> str:
    """Third generation: strip legal forms BEFORE folding accents.

    v2 folds first, and folding is lossy for the very patterns it needs to match:
    NFKD turns Cyrillic й into и + a combining breve, so "ограниченной" becomes
    "ограниченнои" and no longer matches the legal-form pattern, which was written
    with й. The suffix survives as ordinary tokens, and two unrelated Russian LLCs
    then share "ограниченнои" and "с" - enough for a 0.5 Jaccard threshold to call
    them the same company.

    Order here is: casefold, strip legal forms on the unfolded string, then fold,
    then strip punctuation. The measurement in runs/8-entity-resolution keeps v1, v2
    and v3 side by side, because the difference between v2 and v3 is exactly the
    false-positive rate and nothing else.
    """
    s = name.casefold().replace("&", " and ")
    s = re.sub(LEGAL_FORMS, " ", s)
    s = re.sub(CYR_FORMS, " ", s)
    s = re.sub(CN_FORMS, " ", s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^0-9a-z\u00c0-\u024f\u0400-\u04ff\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()
