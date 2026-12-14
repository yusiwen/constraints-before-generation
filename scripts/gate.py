#!/usr/bin/env python3
"""Structural gate for the bilingual book.

The only thing a machine can honestly check about a translation is that it is
still the same book: same chapters, same figures, same code, same terms. So that
is all this gate claims. Whether the English edition argues the same thing as
the Chinese one is REVIEW.md's job, done by a human reading both.

Exit code is 0 only when every check passes. `--selftest` proves the checks can
still fail, because a gate that has quietly stopped being able to fail reports
success for everything after it.

Standard library only: the gate has to run in the flake's bare python3 too.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("zh", "en")
CHAPTER = "index.md"

# Bands per language, in each language's own unit: CJK characters and words.
ZH_BAND = (3000, 4300)
ZH_DEEP_MAX = 6000
EN_BAND = (1800, 2900)
EN_DEEP_MAX = 3900

STATUS_RE = re.compile(r"<!--\s*status:\s*([a-z]+)")
STATUSES = ("outline", "draft", "review", "done")
BANDED = ("draft", "review", "done")

CHAPTER_DIR_RE = re.compile(r"^(\d\d)-[a-z0-9-]+$")
SUMMARY_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"^\s*```(.*)$")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*")
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")


# --------------------------------------------------------------------------- io


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def chapter_dirs(root: Path, lang: str) -> dict[str, Path]:
    base = root / "src" / lang
    if not base.is_dir():
        return {}
    return {
        p.name: p
        for p in sorted(base.iterdir())
        if p.is_dir() and (p / CHAPTER).is_file()
    }


def status_of(text: str) -> str:
    m = STATUS_RE.search(text)
    return m.group(1) if m else "missing"


def prose(text: str) -> str:
    """Body prose only: no code fences, no HTML comments, no tables, no meta quotes.

    Meta quotes (`> **论点**` / `> **Thesis**`) are bookkeeping, and counting them
    would let a chapter pass the band on its own outline.
    """
    out: list[str] = []
    in_fence = False
    in_comment = False
    for line in text.splitlines():
        if in_comment:
            if "-->" in line:
                in_comment = False
            continue
        if "<!--" in line:
            if "-->" not in line.split("<!--", 1)[1]:
                in_comment = True
            line = re.sub(r"<!--.*?-->", "", line)
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("|") or stripped.startswith(">"):
            continue
        out.append(line)
    return "\n".join(out)


def count(text: str, lang: str) -> int:
    body = prose(text)
    return len(CJK_RE.findall(body)) if lang == "zh" else len(WORD_RE.findall(body))


def code_blocks(text: str) -> list[tuple[str, str]]:
    """Every fenced block as (info string, body). Byte equality is the test."""
    blocks: list[tuple[str, str]] = []
    info = None
    buf: list[str] = []
    for line in text.splitlines():
        if info is None:
            m = FENCE_RE.match(line)
            if m:
                info = m.group(1).strip()
                buf = []
            continue
        if FENCE_RE.match(line):
            blocks.append((info, "\n".join(buf)))
            info = None
            continue
        buf.append(line)
    return blocks


def images(text: str) -> set[str]:
    return {m for m in IMAGE_RE.findall(text)}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ----------------------------------------------------------------------- checks


def check_twins(root: Path, errs: list[str]) -> None:
    zh = chapter_dirs(root, "zh")
    en = chapter_dirs(root, "en")
    for slug in sorted(set(zh) - set(en)):
        errs.append(f"structure: {slug} exists in src/zh but not in src/en")
    for slug in sorted(set(en) - set(zh)):
        errs.append(f"structure: {slug} exists in src/en but not in src/zh")
    for lang in LANGS:
        base = root / "src" / lang
        if not base.is_dir():
            errs.append(f"structure: src/{lang}/ is missing")
            continue
        for p in sorted(base.iterdir()):
            if not p.is_dir() or (p / CHAPTER).is_file():
                continue
            # A directory that holds prose but no index.md is a half-made page;
            # figures/ and other asset dirs legitimately have no chapter file.
            if any(f.suffix == ".md" for f in p.iterdir()):
                errs.append(f"structure: src/{lang}/{p.name}/ has markdown but no {CHAPTER}")


def check_numbering(root: Path, errs: list[str]) -> None:
    nums = []
    for slug in chapter_dirs(root, "zh"):
        m = CHAPTER_DIR_RE.match(slug)
        if m:
            nums.append(int(m.group(1)))
        elif not (slug.startswith("appendix-") or slug == "00-preface"):
            errs.append(f"numbering: {slug} is neither NN-slug, 00-preface nor appendix-*")
    if not nums:
        return
    expected = list(range(0, max(nums) + 1))
    if sorted(nums) != expected:
        missing = sorted(set(expected) - set(nums))
        dupes = sorted({n for n in nums if nums.count(n) > 1})
        errs.append(f"numbering: chapter numbers are not 00..{max(nums)} (missing {missing}, dup {dupes})")


def summary_links(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [m.strip() for m in SUMMARY_LINK_RE.findall(read(path)) if not m.startswith("http")]


def check_summary(root: Path, errs: list[str]) -> None:
    zh = summary_links(root / "src" / "zh" / "SUMMARY.md")
    en = summary_links(root / "src" / "en" / "SUMMARY.md")
    if not zh or not en:
        errs.append("summary: a SUMMARY.md is missing or lists no chapters")
        return
    if zh != en:
        for i, (a, b) in enumerate(zip(zh, en)):
            if a != b:
                errs.append(f"summary: order/target differs at #{i + 1}: zh={a} en={b}")
                break
        if len(zh) != len(en):
            errs.append(f"summary: zh lists {len(zh)} pages, en lists {len(en)}")
    for lang in LANGS:
        links = summary_links(root / "src" / lang / "SUMMARY.md")
        for link in links:
            if not (root / "src" / lang / link).is_file():
                errs.append(f"summary: src/{lang}/SUMMARY.md points at missing {link}")
        tracked = {str(Path(link)) for link in links}
        for slug, d in chapter_dirs(root, lang).items():
            rel = f"{slug}/{CHAPTER}"
            if rel not in tracked:
                errs.append(f"summary: src/{lang}/{rel} is not listed in SUMMARY.md")


def check_lengths(root: Path, rows: list[list[str]], errs: list[str]) -> None:
    zh = chapter_dirs(root, "zh")
    en = chapter_dirs(root, "en")
    for slug in sorted(set(zh) & set(en)):
        tz, te = read(zh[slug] / CHAPTER), read(en[slug] / CHAPTER)
        sz, se = status_of(tz), status_of(te)
        cz, ce = count(tz, "zh"), count(te, "en")
        is_appendix = slug.startswith("appendix-")
        verdict = "outline" if sz == "outline" or se == "outline" else "ok"

        if sz not in STATUSES or se not in STATUSES:
            errs.append(f"status: {slug} has no <!-- status: ... --> marker in both languages "
                        f"(zh={sz}, en={se})")
            verdict = "status?"
        elif sz == "outline" or se == "outline":
            pass
        elif is_appendix:
            pass
        else:
            for lang_id, c, band, deep in (("zh", cz, ZH_BAND, ZH_DEEP_MAX), ("en", ce, EN_BAND, EN_DEEP_MAX)):
                if c < band[0]:
                    errs.append(f"length: {slug} [{lang_id}] {c} is under {band[0]}")
                    verdict = "short"
                elif c > deep:
                    errs.append(f"length: {slug} [{lang_id}] {c} is over the deep cap {deep}")
                    verdict = "over"
                elif c > band[1]:
                    verdict = "deep"
        rows.append([slug, sz, str(cz), str(ce), verdict])


def check_code(root: Path, errs: list[str]) -> None:
    zh, en = chapter_dirs(root, "zh"), chapter_dirs(root, "en")
    for slug in sorted(set(zh) & set(en)):
        bz = code_blocks(read(zh[slug] / CHAPTER))
        be = code_blocks(read(en[slug] / CHAPTER))
        if len(bz) != len(be):
            errs.append(f"code: {slug} has {len(bz)} blocks in zh, {len(be)} in en")
            continue
        for i, ((iz, cz), (ie, ce)) in enumerate(zip(bz, be), start=1):
            if cz != ce:
                errs.append(f"code: {slug} block #{i} differs between languages")


def check_figures(root: Path, errs: list[str]) -> None:
    zh, en = chapter_dirs(root, "zh"), chapter_dirs(root, "en")
    for slug in sorted(set(zh) & set(en)):
        iz = images(read(zh[slug] / CHAPTER))
        ie = images(read(en[slug] / CHAPTER))
        for missing in sorted(iz - ie):
            errs.append(f"figures: {slug} refers to {missing} in zh but not in en")
        for missing in sorted(ie - iz):
            errs.append(f"figures: {slug} refers to {missing} in en but not in zh")


def check_assets(root: Path, errs: list[str]) -> None:
    src = root / "figures"
    if not src.is_dir():
        return
    for f in sorted(src.iterdir()):
        if f.is_dir() or f.name.startswith("."):
            continue
        want = sha(f)
        for lang in LANGS:
            copy = root / "src" / lang / "figures" / f.name
            if not copy.is_file():
                errs.append(f"assets: src/{lang}/figures/{f.name} is missing "
                            f"(run scripts/sync-assets.py)")
            elif sha(copy) != want:
                errs.append(f"assets: src/{lang}/figures/{f.name} differs from figures/{f.name}")


def check_terms(root: Path, errs: list[str]) -> None:
    table = root / "data" / "terms.tsv"
    if not table.is_file():
        errs.append("terms: data/terms.tsv is missing")
        return
    zh_page = root / "src" / "zh" / "appendix-a-terms" / CHAPTER
    en_page = root / "src" / "en" / "appendix-a-terms" / CHAPTER
    if not zh_page.is_file() or not en_page.is_file():
        errs.append("terms: appendix-a-terms is missing in one language")
        return
    tz, te = read(zh_page), read(en_page)
    for line in read(table).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = [p.strip() for p in line.split("\t")]
        if len(parts) < 2:
            errs.append(f"terms: malformed row in data/terms.tsv: {line!r}")
            continue
        zt, et = parts[0], parts[1]
        if zt not in tz:
            errs.append(f"terms: {zt!r} is in terms.tsv but not in the Chinese appendix")
        if et not in te:
            errs.append(f"terms: {et!r} is in terms.tsv but not in the English appendix")


# Closers every chapter carries in both editions. A section present in one language only is
# how a translation quietly becomes a different book, so the parity check asserts these exist
# together - the same failure the pasted-code checker blocks for code blocks.
# (name, zh matcher, en matcher). The summary matcher anchors on the start of the heading, so
# "Five, one sentence each" does not count as a summary; the other two look for the phrase
# anywhere, because appendix F titles its section "Running the exercises".
STRUCTURAL = (
    ("summary", lambda h: h.startswith("## 一句话"), lambda h: h.startswith("## one sentence")),
    ("run-it", lambda h: "自己跑一遍" in h, lambda h: "run it yourself" in h),
    ("exercises", lambda h: "练习" in h, lambda h: "exercises" in h),
)

# A citation can name several chapters at once ("第 5、12 章", "chapters 5, 8 and 11"), so both
# patterns capture the whole group and the numbers are split out of it.
ZH_CHAPTER_REF = re.compile(r"第\s*(\d+(?:\s*[、,，和与及]\s*\d+)*)\s*章")
EN_CHAPTER_REF = re.compile(r"[Cc]hapters?\s+(\d+(?:\s*(?:,\s*and\s+|,\s*|and\s+)\s*\d+)*)")


def _numbers(group: str) -> set[int]:
    return {int(n) for n in re.findall(r"\d+", group)}


def chapter_refs(text: str, lang: str) -> set[int]:
    pattern = ZH_CHAPTER_REF if lang == "zh" else EN_CHAPTER_REF
    out: set[int] = set()
    for group in pattern.findall(text):
        out |= _numbers(group)
    return out


def strip_blocks(text: str) -> str:
    """Citations inside fenced blocks are code, and code is covered by check_code."""
    return re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)


def check_parity(root: Path, errs: list[str]) -> None:
    zh, en = chapter_dirs(root, "zh"), chapter_dirs(root, "en")
    for slug in sorted(set(zh) & set(en)):
        tz, te = read(zh[slug] / CHAPTER), read(en[slug] / CHAPTER)
        if status_of(tz) == "outline" or status_of(te) == "outline":
            continue
        rz = chapter_refs(strip_blocks(tz), "zh")
        re_ = chapter_refs(strip_blocks(te), "en")
        for n in sorted(rz - re_):
            errs.append(f"parity: {slug} cites chapter {n} in zh but not in en")
        for n in sorted(re_ - rz):
            errs.append(f"parity: {slug} cites chapter {n} in en but not in zh")
        heads_z = [l.lower() for l in tz.splitlines() if l.startswith("## ")]
        heads_e = [l.lower() for l in te.splitlines() if l.startswith("## ")]
        for name, mz, me in STRUCTURAL:
            hz = any(mz(h) for h in heads_z)
            he = any(me(h) for h in heads_e)
            if hz != he:
                errs.append(f"parity: {slug} has the {name} section in {'zh' if hz else 'en'} only")


CHECKS = (
    ("structure", check_twins),
    ("numbering", check_numbering),
    ("summary", check_summary),
    ("code", check_code),
    ("figures", check_figures),
    ("assets", check_assets),
    ("terms", check_terms),
    ("parity", check_parity),
)


def run(root: Path, rows: list[list[str]] | None = None) -> list[str]:
    errs: list[str] = []
    for _, fn in CHECKS:
        fn(root, errs)
    check_lengths(root, rows if rows is not None else [], errs)
    return errs


# --------------------------------------------------------------------- selftest


def _fixture(base: Path) -> Path:
    """A minimal valid twin-tree book, with the interesting bits filled in."""
    for lang, title in (("zh", "中文"), ("en", "English")):
        d = base / "src" / lang
        (d / "00-preface").mkdir(parents=True)
        (d / "01-chapter").mkdir()
        (d / "appendix-a-terms").mkdir()
        (d / "figures").mkdir()
        (d / "00-preface" / CHAPTER).write_text("<!-- status: outline -->\n# 前言\n", encoding="utf-8")
        (d / "01-chapter" / CHAPTER).write_text(
            "<!-- status: outline -->\n# " + title + "\n\n```python\nprint(1)\n```\n", encoding="utf-8"
        )
        term = "契约层" if lang == "zh" else "contract layer"
        (d / "appendix-a-terms" / CHAPTER).write_text(f"<!-- status: outline -->\n# 术语\n{term}\n", encoding="utf-8")
        (d / "SUMMARY.md").write_text(
            "# Summary\n[前言](00-preface/index.md)\n# P\n- [1](01-chapter/index.md)\n"
            "[附录](appendix-a-terms/index.md)\n",
            encoding="utf-8",
        )
    (base / "figures").mkdir()
    (base / "data").mkdir()
    (base / "data" / "terms.tsv").write_text("契约层\tcontract layer\n", encoding="utf-8")
    return base


def selftest() -> int:
    failures = 0

    def expect(name: str, root: Path, needle: str, want_error: bool = True) -> None:
        nonlocal failures
        errs = run(root)
        hit = any(needle in e for e in errs)
        ok = hit if want_error else not errs
        print(f"  [{'ok' if ok else 'FAIL'}] {name}: "
              f"{'caught' if hit else 'not caught' if want_error else 'clean'}")
        if not ok:
            failures += 1
            for e in errs[:5]:
                print(f"        {e}")

    tmp = Path(tempfile.mkdtemp(prefix="cbg-gate-"))
    try:
        good = _fixture(tmp / "good")
        expect("a clean twin tree passes", good, "", want_error=False)

        p = _fixture(tmp / "missing-twin")
        shutil.rmtree(p / "src" / "en" / "01-chapter")
        expect("a chapter missing in en is caught", p, "exists in src/zh but not")

        p = _fixture(tmp / "code-drift")
        (p / "src" / "en" / "01-chapter" / CHAPTER).write_text(
            "<!-- status: outline -->\n# English\n\n```python\nprint(2)\n```\n", encoding="utf-8")
        expect("a code block that drifted is caught", p, "block #1 differs")

        p = _fixture(tmp / "short-draft")
        for lang in LANGS:
            (p / "src" / lang / "01-chapter" / CHAPTER).write_text(
                f"<!-- status: draft -->\n# {'标题' if lang == 'zh' else 'Title'}\n\n太短。\n",
                encoding="utf-8")
        expect("a draft far under the band is caught", p, "is under")

        p = _fixture(tmp / "orphan")
        (p / "src" / "zh" / "02-orphan").mkdir()
        (p / "src" / "en" / "02-orphan").mkdir()
        for lang in LANGS:
            (p / "src" / lang / "02-orphan" / CHAPTER).write_text(
                "<!-- status: outline -->\n# x\n", encoding="utf-8")
        expect("a page missing from SUMMARY is caught", p, "not listed in SUMMARY")

        p = _fixture(tmp / "asset-drift")
        (p / "figures" / "f.png").write_bytes(b"a")
        for lang in LANGS:
            (p / "src" / lang / "figures" / "f.png").write_bytes(b"b")
        expect("a stale figure copy is caught", p, "differs from figures/")

        p = _fixture(tmp / "term-gap")
        (p / "src" / "en" / "appendix-a-terms" / CHAPTER).write_text(
            "<!-- status: outline -->\n# Terms\nno pairs here\n", encoding="utf-8")
        expect("a term missing from the English appendix is caught", p, "not in the English appendix")

        p = _fixture(tmp / "dropped-section")
        (p / "src" / "zh" / "01-chapter" / CHAPTER).write_text(
            "<!-- status: draft -->\n# 中文\n\n```python\nprint(1)\n```\n\n## 练习\n\n一、二。\n",
            encoding="utf-8",
        )
        (p / "src" / "en" / "01-chapter" / CHAPTER).write_text(
            "<!-- status: draft -->\n# English\n\n```python\nprint(1)\n```\n",
            encoding="utf-8",
        )
        expect("a section present in one edition only is caught", p, "parity:")

        p = _fixture(tmp / "dropped-ref")
        for lang in LANGS:
            body = ("<!-- status: draft -->\n# " + ("中文" if lang == "zh" else "English")
                    + "\n\n```python\nprint(1)\n```\n\n" + ("参见第 7 章。" if lang == "zh" else "see nothing.") + "\n")
            (p / "src" / lang / "01-chapter" / CHAPTER).write_text(body, encoding="utf-8")
        expect("a cross-reference present in one edition only is caught", p, "cites chapter 7 in zh")

        p = _fixture(tmp / "statusless")
        (p / "src" / "zh" / "01-chapter" / CHAPTER).write_text("# 标题\n", encoding="utf-8")
        expect("a page without a status marker is caught", p, "no <!-- status")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"selftest: {'ok' if failures == 0 else str(failures) + ' check(s) cannot fail'}")
    return 0 if failures == 0 else 1


# ------------------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser(description="structural gate for the bilingual book")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    rows: list[list[str]] = []
    errs = run(args.root, rows)

    if not args.quiet:
        w = max((len(r[0]) for r in rows), default=10)
        print(f"{'chapter'.ljust(w)}  status    zh      en    verdict")
        for slug, st, cz, ce, verdict in rows:
            print(f"{slug.ljust(w)}  {st.ljust(7)} {cz.rjust(5)} {ce.rjust(5)}    {verdict}")
        print()

    for e in errs:
        print(f"[FAIL] {e}")
    if errs:
        print(f"\ngate: {len(errs)} problem(s)")
        return 1
    print("gate: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
