#!/usr/bin/env python3
"""Keep the licensing statements from rotting.

A repository whose README says "code Apache-2.0, prose CC BY-NC-SA 4.0" but whose
licence files were never added, or were added and then edited into something else,
is worse than one that says nothing: the reader has a citation to trust and no way
to check it. This script checks the four claims the repository makes about itself.

It checks text, not law: the presence of the canonical clauses, the scope table
naming the right paths, and the packaging metadata pointing at the same licence.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APACHE_MARKERS = [
    "Apache License",
    "Version 2.0, January 2004",
    "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION",
    "END OF TERMS AND CONDITIONS",
]
CC_MARKERS = [
    "Attribution-NonCommercial-ShareAlike 4.0 International",
    "Section 3 -- License Conditions",
    "creativecommons.org/licenses/by-nc-sa/4.0/",
]


def check() -> list[str]:
    errs: list[str] = []

    apache = ROOT / "LICENSE"
    if not apache.exists():
        errs.append("licence: LICENSE is missing (code is Apache-2.0)")
    else:
        text = apache.read_text(encoding="utf-8")
        for marker in APACHE_MARKERS:
            if marker not in text:
                errs.append(f"licence: LICENSE lacks the clause {marker!r}")

    cc = ROOT / "LICENSE-BOOK.md"
    if not cc.exists():
        errs.append("licence: LICENSE-BOOK.md is missing (prose is CC BY-NC-SA 4.0)")
    else:
        text = cc.read_text(encoding="utf-8")
        for marker in CC_MARKERS:
            if marker not in text:
                errs.append(f"licence: LICENSE-BOOK.md lacks {marker!r}")
        if "CC BY-NC-SA 4.0" not in text:
            errs.append("licence: LICENSE-BOOK.md does not name its own licence")
        # The scope table has to stay honest: these are the paths it promises.
        for scope in ("cbg/", "scripts/", "src/", "data/case/"):
            if scope not in text:
                errs.append(f"licence: LICENSE-BOOK.md does not state the scope of {scope}")

    pyproject = ROOT / "pyproject.toml"
    if not pyproject.exists():
        errs.append("licence: pyproject.toml is missing")
    else:
        meta = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        project = meta.get("project", {})
        lic = project.get("license")
        if lic != {"file": "LICENSE"}:
            errs.append(f"licence: pyproject.toml licence is {lic!r}, expected the LICENSE file")
        if project.get("dependencies"):
            errs.append(
                "licence: pyproject.toml declares runtime dependencies "
                f"{project['dependencies']!r} — the book's first promise is a zero-install run"
            )
        req = project.get("requires-python", "")
        if req != ">=3.11":
            errs.append(f"licence: pyproject.toml requires-python is {req!r}, appendix F states >=3.11")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in ("LICENSE", "LICENSE-BOOK.md", "Apache-2.0", "CC BY-NC-SA 4.0"):
        if needle not in readme:
            errs.append(f"licence: README does not mention {needle}")
    return errs


def main() -> int:
    errs = check()
    if errs:
        for e in errs:
            print(f"  [FAIL] {e}", file=sys.stderr)
        return 1
    if "--quiet" not in sys.argv:
        print("licences: Apache-2.0 (code), CC BY-NC-SA 4.0 (book), data sources stated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
