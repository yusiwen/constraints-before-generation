<!-- status: draft -->

# Appendix C　Evaluation and Attribution Templates

> **Thesis**: The table templates used in chapters 16 and 17, ready to copy into a project repository — and the linter that ships with them is what makes them rules rather than advice.
>
> **Deliverable**: Four templates (`templates/`) plus a mechanical linter for filled tables, with evidence that three deliberately broken tables are each caught

## A table header is advice; a table header plus a linter is a rule

A template that is only column names tells you how to write. A template with a checker tells you what must hold before anyone reads it.

The two main templates here come from tables this book **actually filled** (chapter 12's policy grid, chapter 17's thirty bad samples), so the columns are not guesses: a column that turned out to be insufficient announced itself during filling.

All four templates are generated under `templates/`:

| File | Purpose | From |
|---|---|---|
| `eval-table.md` | one row per arm, both denominators side by side | chapter 16 |
| `attribution-table.md` | one row per bad sample, with evidence | chapter 17 |
| `definitions-table.md` | the definitions table: denominator and label per metric | chapter 15 |
| `degradation-matrix.md` | policy × violation-level grid | chapter 12 |

## The four checks, each one a real mistake

```text
sum           admitted + uncertain + refused + dropped == records
rate          every percentage equals its own counts, within half a point
denominator   every row says whose rate it is
evidence      every attribution row carries its evidence
```

None of the four came from a methodology; each is a mistake this book made or nearly published:

- **sum**: counts that do not add up mean somebody edited the row by hand. All 32 rows here (4×4 policies × 2 populations) do add up — not by luck, but because the linter would not let them not.
- **rate**: `43%` against `172/400` differs visibly, but five points of drift reads like a finding. Chapter 19's two denominators (40/40 and 0/400) are where this check comes from.
- **denominator**: the number `91%` was very nearly published in chapter 16. It pooled 40 injected faults with 400 real records; it is a rate of neither.
- **evidence**: attribution with no evidence is a guess wearing a column header. Each of chapter 17's thirty samples states its `evidence` (which file, which field) and its `verify` (which command recomputes it).

## Measured: the real tables pass, the broken ones are caught

Running against this repository's own artefacts:

```text
eval table:        32 rows, 1 problem(s)
attribution table: 30 rows, 0 problems, {'data': 7, 'ontology': 17, 'implementation': 6, 'model': 0}
definitions table:  3 rows, 0 problems
```

That one is a warning rather than a failure, and it deserves its own line:

```
warning: rows carry 2 denominators (faults, real) over 32 arms that re-judge
the same records; pooling them would report 5440/7040 = 77.3%, which is a
rate of neither population
```

77.3% means nothing, and it can be computed — **that gap between "can be computed" and "should be reported"** is why the check exists: it makes the wrong action (adding denominators together) visible on a machine.

Three deliberately broken tables, each caught by its own check:

| How it was broken | What the linter said |
|---|---|
| one row's `refused` +1 | `sum: row 1 (accept/accept on faults) counts add to 41, records says 40` |
| one `rate` +7 points | `rate: row 1 (accept/accept on faults) says 107.0%, its counts say 100.00%` |
| an `evidence` cell emptied | `evidence: row 1 (A-RU) has no evidence` |

**That is the part worth copying out of this appendix**: not "I have templates", but "I showed what the templates stop".

## The linter itself

The core check, for the evaluation table:

<!-- code: cbg/evallint.py#lint_eval -->
```python
def lint_eval(rows: list[dict]) -> list[str]:
    """Four checks, each one a mistake this book has made or nearly published."""
    problems: list[str] = []
    for i, r in enumerate(rows):
        label = f"row {i + 1} ({r.get('arm', '?')})"
        parts = ("admitted", "uncertain", "refused", "dropped")
        total = sum(int(r.get(c, 0) or 0) for c in parts)
        if total != int(r.get("records", 0) or 0):
            problems.append(f"sum: {label} counts add to {total}, records says {r.get('records')}")
        denom = int(r.get("denominator") or 0) if isinstance(r.get("denominator"), int) else None
        if not r.get("denominator"):
            problems.append(f"denominator: {label} does not say what its rate is a rate of")
        elif denom is not None and denom != int(r.get("records", 0) or 0):
            problems.append(f"denominator: {label} denominator {denom} != records {r.get('records')}")
        elif not isinstance(r.get("denominator"), int) and not str(r.get("denominator", "")).strip():
            problems.append(f"denominator: {label} is empty")
        rate = r.get("rate")
        if rate is not None:
            records = int(r.get("records", 0) or 0)
            expected = (int(r.get("silent", 0) or 0) / records * 100) if records else None
            if expected is None:
                problems.append(f"rate: {label} has a rate but no records")
            elif abs(float(rate) - expected) > 0.5:
                problems.append(f"rate: {label} says {rate}%, its counts say {expected:.2f}%")
    denominators = {str(r.get("denominator")) for r in rows if r.get("denominator")}
    if len(denominators) > 1:
        pooled = sum(int(r.get("silent", 0) or 0) for r in rows)
        total = sum(int(r.get("records", 0) or 0) for r in rows)
        # Not a lint failure: a legal table. It is a warning because the book's 91% mistake
        # was exactly this sum, computed over two populations and reported as one rate.
        problems.append(
            f"warning: rows carry {len(denominators)} denominators ({', '.join(sorted(denominators))}) "
            f"over {len(rows)} arms that re-judge the same records; pooling them would report "
            f"{pooled}/{total} = {pooled / total * 100:.1f}%, which is a rate of neither population"
        )
    return problems
```

Note what it does **not** do: it does not judge whether the numbers are true, only whether the table is self-consistent. A linter should not pretend to know whether 172 is real; what it can establish is whether 172/400 agrees with 43%, whether the four parts sum to the total, and whether the row names its population. **Consistency is mechanical; truth is not** — keeping those apart is what lets a checker stay useful for years.

## What each template insists on

**Evaluation table**: one row per arm, and the `arm` cell names the one thing that differs from the other rows. A row that changes two things is not a row, it is two rows.

**Attribution table**: one row per sample, never one row per category. An aggregated attribution table cannot be audited — you cannot ask "why is this one a data problem" because that row no longer exists. This book's thirty samples come out `data 7 / ontology 17 / implementation 6 / model 0`, and the `model 0` cell only holds up in a per-sample table (chapter 17 says why: there is no model stage in this round).

**Definitions table**: three things per metric — definition, denominator, label (measured / derived / declared). A ledger without labels cannot be audited; a metric without a denominator is a rumour.

**Degradation matrix**: policy × violation level, two populations side by side. It answers one question — what happens after a violation is found — and that question must be answered against both populations separately.

## Run it yourself

```bash
python3 -m cbg.evallint --out runs/C-eval-templates   # writes templates/ and lints this repo's own tables
```

Artefacts: the four templates under `templates/`, plus `runs/C-eval-templates/{metrics.json,report.md}`. The linter reads this repository's committed artefacts (`runs/12-degradation`, `runs/15-ledger`, `bad_samples/samples.jsonl`), so **it checks this book, not a fixture**.

## Exercises

**One, judgement.** Someone hands you a table: three rows — baseline, with constraints, with constraints plus review — each with an "accuracy" of 0.61 / 0.68 / 0.71, and no denominator. Using this appendix's four checks, what three questions do you ask first? If the answer is "the three batches were 100, 240 and 240 records", can the table pass the linter now, and what is still missing?

**Two, hands-on.** Add a fifth check to `lint_eval`: **the same `arm` name appearing twice must fail** (copy-pasted rows are the most common contamination in these tables). Then run it against this repository's 32 rows and confirm no false positive, and duplicate one row by hand and confirm it fires. Finally answer: why is this check easier to get right than "check whether the numbers are plausible"?
