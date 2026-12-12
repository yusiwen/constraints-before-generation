#!/usr/bin/env python3
"""Cohen's kappa between two label files, plus the disagreements as a list.

The disagreements are the deliverable: each one names a pair of definitions the
codebook failed to separate. A single number tells nobody what to rewrite.

Rules this implements, because each of them has produced a wrong number before:

  * Blank answers are excluded from the computation and counted out loud. A
    missing label on both sides looks like agreement to a naive kappa, so two
    people each skipping half the sheet can score 1.0.
  * A row present on one side only is excluded too, not scored as a mismatch.
  * Per-class kappa is one-vs-rest and is printed next to raw per-class recall,
    because a concentrated label set gives high raw agreement with a low kappa.
  * The exit code fails the round when overall kappa is under the floor, so a CI
    step or a shell script cannot miss it.

    python3 scripts/kappa.py annotation/labels-raterA.jsonl annotation/labels-raterB.jsonl
    python3 scripts/kappa.py ... --floor 0.6 --json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def load(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{n}: not JSON ({exc})") from exc
        label = row.get("label")
        if label:
            out[row["id"]] = label
    return out


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa. Returns None when it is undefined (one rater used a single
    value for everything), which is different from 0.0 and must be said so."""
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for a, b in pairs if a == b) / n
    ca = Counter(a for a, _ in pairs)
    cb = Counter(b for _, b in pairs)
    pe = sum(ca[k] / n * cb[k] / n for k in set(ca) | set(cb))
    if pe == 1:
        return None
    return (po - pe) / (1 - pe)


def one_vs_rest(pairs: list[tuple[str, str]], cls: str) -> tuple[float, float, int]:
    """(kappa, raw accuracy, support) treating `cls` as positive."""
    sub = [("Y" if a == cls else "N", "Y" if b == cls else "N") for a, b in pairs]
    acc = sum(1 for a, b in sub if a == b) / len(sub) if sub else 0.0
    k = kappa(sub)
    return (k if k is not None else float("nan")), acc, sum(1 for a, _ in sub if a == "Y")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("--floor", type=float, default=0.6)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    a, b = load(args.a), load(args.b)
    common = sorted(set(a) & set(b))
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    pairs = [(a[i], b[i]) for i in common]

    k = kappa(pairs)
    po = sum(1 for x, y in pairs if x == y) / len(pairs) if pairs else 0.0
    classes = sorted(set(x for x, _ in pairs) | set(y for _, y in pairs))

    per_class = {}
    for cls in classes:
        ck, acc, support = one_vs_rest(pairs, cls)
        per_class[cls] = {"kappa": None if ck != ck else round(ck, 4), "agree": round(acc, 4), "support_a": support}

    disagreements = [
        {"id": i, "a": x, "b": y} for i, (x, y) in zip(common, pairs) if x != y
    ]
    matrix = Counter((x, y) for x, y in pairs)

    result = {
        "items_scored": len(pairs),
        "only_in_a": len(only_a),
        "only_in_b": len(only_b),
        "raw_agreement": round(po, 4),
        "kappa": None if k is None else round(k, 4),
        "floor": args.floor,
        "passes_floor": (k is not None and k >= args.floor),
        "per_class": per_class,
        "confusion": {f"{x}->{y}": n for (x, y), n in sorted(matrix.items())},
        "disagreements": disagreements,
    }

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"scored {len(pairs)} items  (only in A: {len(only_a)}, only in B: {len(only_b)})")
        print(f"raw agreement {po:.3f}")
        if k is None:
            print("kappa: undefined - at least one rater used a single label for everything")
        else:
            verdict = "passes" if k >= args.floor else "BELOW FLOOR"
            print(f"kappa {k:.3f}  (floor {args.floor})  {verdict}")
        print()
        print(f"{'class':12} {'kappa':>7} {'agree':>7}  support")
        for cls, v in per_class.items():
            kk = "n/a" if v["kappa"] is None else f"{v['kappa']:.3f}"
            print(f"{cls:12} {kk:>7} {v['agree']:>7.3f}  {v['support_a']}")
        if disagreements:
            print()
            print("disagreements (each one is a definition to rewrite):")
            for d in disagreements:
                print(f"  {d['id']}: A={d['a']}  B={d['b']}")

    if k is None:
        return 2
    return 0 if k >= args.floor else 1


if __name__ == "__main__":
    sys.exit(main())
