#!/usr/bin/env python3
"""Keep the code pasted into the book identical to the code that ran.

A book that pastes implementation is a book that drifts: the snippet is copied,
the module is edited, and six months later the text teaches something the
repository does not do. Chapter 1 already argues that a claim without provenance
cannot be checked; a code block without provenance is the same failure.

So every pasted block carries a marker naming the exact object it came from:

    <!-- code: cbg/validate.py#decide -->
    ```python
    def decide(...):
        ...
    ```

This script imports that object, takes `inspect.getsource`, and compares it
byte-for-byte with the block. It also asserts both editions paste the same set of
markers, because a block dropped in translation is how a bilingual book quietly
becomes two books.

Standard library only, like everything else here.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = re.compile(r"<!--\s*code:\s*([A-Za-z0-9_./]+)#([A-Za-z0-9_]+)\s*-->")
FENCE = re.compile(r"^```[a-z]*$")


def pasted(text: str) -> list[tuple[str, str, str]]:
    """(module path, object name, block body) for every marked block."""
    out = []
    lines = text.splitlines()
    in_fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            # A marker shown as an example (appendix F does this) lives inside a
            # fence and is not a real locator.
            continue
        m = MARKER.search(line)
        if not m:
            continue
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j >= len(lines) or not lines[j].startswith("```"):
            out.append((m.group(1), m.group(2), "\0missing-fence"))
            continue
        body = []
        k = j + 1
        while k < len(lines) and not lines[k].startswith("```"):
            body.append(lines[k])
            k += 1
        out.append((m.group(1), m.group(2), "\n".join(body)))
    return out


def module_for(rel: str):
    """Import the real module, not a stand-in built from the file path.

    Several modules here import siblings relatively (`from .schema import ...`), so
    a spec loaded from a bare path has no parent package and fails. Importing the
    package properly is also what makes `inspect.getsource` resolve to the file the
    reader would open.
    """
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    mod_name = rel.removesuffix(".py").replace("/", ".")
    return importlib.import_module(mod_name)


def check(root: Path) -> list[str]:
    errs: list[str] = []
    seen: dict[str, set[tuple[str, str]]] = {}
    for lang in ("zh", "en"):
        seen[lang] = set()
        for page in sorted((root / "src" / lang).glob("*/index.md")):
            text = page.read_text(encoding="utf-8")
            for rel, name, body in pasted(text):
                seen[lang].add((rel, name))
                if body == "\0missing-fence":
                    errs.append(f"code: {lang}/{page.parent.name} has a marker for {rel}#{name} with no fenced block after it")
                    continue
                try:
                    mod = module_for(rel)
                    obj = getattr(mod, name)
                except (ImportError, AttributeError, FileNotFoundError) as exc:
                    errs.append(f"code: {lang}/{page.parent.name} pastes {rel}#{name} which cannot be resolved ({exc.__class__.__name__})")
                    continue
                actual = inspect.getsource(obj).strip("\n")
                if body.strip("\n") != actual:
                    errs.append(
                        f"code: {lang}/{page.parent.name} pasted {rel}#{name} differs from the module "
                        f"({len(body.splitlines())} lines pasted, {len(actual.splitlines())} in source)"
                    )
    for only_zh in sorted(seen["zh"] - seen["en"]):
        errs.append(f"code: {only_zh[0]}#{only_zh[1]} is pasted in zh but not in en")
    for only_en in sorted(seen["en"] - seen["zh"]):
        errs.append(f"code: {only_en[0]}#{only_en[1]} is pasted in en but not in zh")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    errs = check(args.root)
    if errs:
        for e in errs:
            print(f"  [FAIL] {e}", file=sys.stderr)
        print(f"pasted code: {len(errs)} problem(s)", file=sys.stderr)
        return 1
    if not args.quiet:
        total = sum(
            len(pasted(p.read_text(encoding="utf-8")))
            for lang in ("zh", "en")
            for p in (args.root / "src" / lang).glob("*/index.md")
        )
        print(f"pasted code: {total} block(s) match their modules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
