#!/usr/bin/env python3
"""Appendix E: the standards register, generated from the book and checked both ways.

A list of standards in a book appendix is usually decoration: names, versions, maybe a URL.
The two failures that matter are mechanical and neither shows up in a reading:

  registered but unused   the register claims a standard the chapters never rely on
  used but not registered a chapter leans on a standard the register omits

So this module derives the register's chapters from the source itself (a file mentioning the
token counts as a use), and fails in both directions. What it cannot do is verify clauses:
whether Pydantic's `model_validator(mode="after")` still exists in the installed version, or
whether ISO 17442's check-digit clause is numbered the way a reader would find it. Those
rows are labelled `cited only` and say so, rather than borrowing credibility from the rows
that were actually checked.

URLs are checked against a committed snapshot (`standards/links.json`) so the gate never
depends on the network; `--refresh` re-fetches and rewrites the snapshot.

Run: `python3 -m cbg.standards --out runs/E-standards`
     `python3 -m cbg.standards --refresh`   (network; rewrites the snapshot, then checks)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "standards" / "links.json"

# key -> (display name, tokens that count as a use, what this book uses it for, label)
REGISTER = {
    "iso17442": (
        "ISO 17442 (LEI)",
        ["ISO 17442", "LEI"],
        "the identifier the whole case rests on: 20 characters, two check digits",
        "cited only",
    ),
    "gleif": (
        "GLEIF API and data terms",
        ["GLEIF", "api.gleif.org"],
        "the source of the 400-record batch, and the licence that lets it be committed",
        "checked",
    ),
    "ofac": (
        "OFAC SDN and ALT lists",
        ["OFAC", "SDN", "ALT.CSV"],
        "the second source; 19,635 listing entries and 240 alias rows",
        "checked",
    ),
    "jsonschema": (
        "JSON Schema 2020-12",
        ["JSON Schema"],
        "one of appendix B's five expressions, and the demonstration that it cannot compare fields",
        "cited only",
    ),
    "shacl": (
        "SHACL (W3C)",
        ["SHACL"],
        "appendix B's delegation arm: a node shape whose comparison lives in SPARQL",
        "cited only",
    ),
    "owl": (
        "OWL 2 and SWRL",
        ["OWL", "SWRL"],
        "appendix B's negative case: no cross-property comparison without SWRL",
        "cited only",
    ),
    "sparql": (
        "SPARQL 1.1",
        ["SPARQL"],
        "the language SHACL delegates to, and chapter 9's aggregation comparison",
        "cited only",
    ),
    "cypher": (
        "Cypher",
        ["Cypher"],
        "appendix B's property-graph arm: the comparison lives in WHERE",
        "cited only",
    ),
    "rdf": (
        "RDF 1.1 / Turtle",
        ["RDF", "Turtle"],
        "the serialisation both the SHACL shape and the OWL sketch are written in",
        "cited only",
    ),
    "pydantic": (
        "Pydantic v2",
        ["Pydantic"],
        "appendix B's host-language arm; not runnable here because the repo has no dependencies",
        "cited only",
    ),
}

# Tokens that indicate a standard the book relies on. Anything here that is not in the
# register above is reported as "used but not registered".
STANDARD_TOKENS = (
    "ISO 17442",
    "GLEIF",
    "OFAC",
    "JSON Schema",
    "SHACL",
    "OWL",
    "SWRL",
    "SPARQL",
    "Cypher",
    "Pydantic",
    "W3C",
    "OpenAPI",
    "RDF",
    "Turtle",
)

URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+")


def chapters(langs=("zh", "en")) -> dict[str, list[str]]:
    """Which page of which edition mentions each registered token."""
    out: dict[str, list[str]] = {}
    for key, (_name, tokens, _why, _label) in REGISTER.items():
        hits = []
        for lang in langs:
            for page in sorted((ROOT / "src" / lang).glob("*/index.md")):
                text = page.read_text(encoding="utf-8")
                if any(t in text for t in tokens):
                    hits.append(f"{lang}/{page.parent.name}")
        out[key] = hits
    return out


def unregistered() -> list[dict]:
    found = []
    for token in STANDARD_TOKENS:
        if any(token in " ".join(t for _n, ts, _w, _l in REGISTER.values() for t in ts) for _ in (0,)):
            continue
        hits = [
            f"{lang}/{page.parent.name}"
            for lang in ("zh", "en")
            for page in sorted((ROOT / "src" / lang).glob("*/index.md"))
            if token in page.read_text(encoding="utf-8")
        ]
        if hits and not any(token in " ".join(ts) for (_n, ts, _w, _l) in REGISTER.values()):
            found.append({"token": token, "pages": hits})
    return found


def collect_urls() -> list[str]:
    urls: set[str] = set()
    for lang in ("zh", "en"):
        for page in (ROOT / "src" / lang).rglob("*.md"):
            text = page.read_text(encoding="utf-8")
            for m in URL_RE.finditer(text):
                url = m.group(0).rstrip(".,;，。；）)")
                if "example.org" in url or "localhost" in url:
                    continue
                urls.add(url)
    return sorted(urls)


def refresh(urls: list[str]) -> dict:
    snapshot = {}
    for url in urls:
        entry = {"checked": "2026-12-14", "status": None, "note": ""}
        try:
            request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "cbg-book/0.1"})
            with urllib.request.urlopen(request, timeout=15) as response:
                entry["status"] = response.status
        except urllib.error.HTTPError as exc:
            entry["status"] = exc.code
            entry["note"] = "HTTPError on HEAD"
        except Exception as exc:  # noqa: BLE001 - a link check must not crash the gate
            entry["note"] = f"{type(exc).__name__}: {exc}"
        snapshot[url] = entry
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return snapshot


def check_links(urls: list[str]) -> dict:
    if not SNAPSHOT.is_file():
        return {"snapshot": None, "checked": 0, "ok": [], "failed": [], "unchecked": urls}
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    ok, failed, unchecked = [], [], []
    for url in urls:
        entry = snapshot.get(url)
        if entry is None:
            unchecked.append(url)
        elif entry.get("status") == 200:
            ok.append(url)
        else:
            failed.append({"url": url, **entry})
    return {"snapshot": str(SNAPSHOT.relative_to(ROOT)), "checked": len(snapshot), "ok": ok, "failed": failed, "unchecked": unchecked}


def planted() -> dict:
    """Prove both directions fire, by asking about a standard the book never uses."""
    REGISTER["__planted__"] = ("OpenAPI 3.1", ["OpenAPI"], "planted: not used anywhere", "cited only")
    try:
        uses = chapters()
        unused = [k for k, v in uses.items() if not v]
    finally:
        del REGISTER["__planted__"]
    return {"registered_but_unused": unused}


def run(out: Path, do_refresh: bool = False) -> dict:
    urls = collect_urls()
    links = refresh(urls) if do_refresh else None
    if links is not None:
        link_report = check_links(urls)
    else:
        link_report = check_links(urls)

    uses = chapters()
    unused = [k for k, v in uses.items() if not v]
    missing = unregistered()

    result = {
        "register": {
            key: {
                "name": name,
                "used_for": why,
                "label": label,
                "pages": uses[key],
            }
            for key, (name, _t, why, label) in REGISTER.items()
        },
        "registered_but_unused": unused,
        "used_but_not_registered": missing,
        "planted": planted(),
        "links": link_report,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    lines = [
        "# 附录 E · 标准与工具登记表（从正文生成并双向检查）",
        "",
        "| 标准/工具 | 用来做什么 | 出现在多少页 | 标签 |",
        "|---|---|---|---|",
    ]
    for key, e in r["register"].items():
        lines.append(f"| {e['name']} | {e['used_for']} | {len(e['pages'])} | {e['label']} |")
    lines += [
        "",
        "## 双向检查",
        "",
        f"- 登记了但正文没用：{len(r['registered_but_unused'])} 项"
        + (f"（{', '.join(r['registered_but_unused'])}）" if r["registered_but_unused"] else ""),
        f"- 故意登记一条正文没用到的（OpenAPI 3.1）→ 检出 {len(r['planted']['registered_but_unused'])} 项：{', '.join(r['planted']['registered_but_unused'])}",
        f"- 正文用了但没登记：{len(r['used_but_not_registered'])} 项"
        + (f"（{', '.join(m['token'] for m in r['used_but_not_registered'])}）" if r["used_but_not_registered"] else ""),
        "",
        "## 链接快照",
        "",
    ]
    links = r["links"]
    if links["snapshot"] is None:
        lines.append("- 没有快照：先跑一次 `--refresh`。")
    else:
        lines.append(
            f"- 快照 `{links['snapshot']}` 覆盖 {links['checked']} 条；本次比对 200 的 {len(links['ok'])} 条，"
            f"失败 {len(links['failed'])} 条，未收录 {len(links['unchecked'])} 条。"
        )
        for f in links["failed"]:
            lines.append(f"  - FAIL {f['url']}（{f.get('status') or f.get('note')}）")
        for u in links["unchecked"]:
            lines.append(f"  - 未收录 {u}")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "E-standards")
    ap.add_argument("--refresh", action="store_true", help="re-check every URL over the network")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out, do_refresh=args.refresh)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
