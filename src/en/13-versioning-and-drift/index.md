<!-- status: draft -->

# Chapter 13　Versioning, Migration, and Drift

> **Thesis**: When the ontology changes, what happens to what was already extracted: re-extract, map, or run two versions. Drift is mostly hidden cost and is always discovered a quarter late.
>
> **Deliverable**: A migration decision table and a minimal migration script — whose correctness is decided by comparing it against a full recompute, not by argument

## Two questions with one thing in common

"The ontology changed" throws off two questions at once, and they get conflated constantly:

1. **The new rule is in; what happens to historical data?** Recompute, apply a delta, or keep both verdicts?
2. **The data moves by itself; is yesterday's number still true?** That is drift.

What the two share: **their cost lands afterwards.** On release day everything looks fine; three months later someone asks why a record vanished from a report, and only then does it emerge that half the history was judged by rules that no longer exist.

This chapter measures both. Drift uses a real second batch of the same sample; migration uses a real v1→v2 comparison.

## Drift: after one day, 1 of 400 records has moved

The repository's batch was sampled from the golden copy of **2026-12-12**. Re-running the same sampling conditions against **2026-12-13** gives a second batch:

| Item | Value |
|---|---|
| Same LEI in both batches | **400** |
| Only in A / only in B | 0 / 0 |
| Records with at least one changed field | **1** |
| Fields that moved | `lastUpdateDate` 1, `registrationStatus` 1 |

The constraint counts moved with it: C5 goes from **172 to 173** (+1).

It is worth seeing exactly what that one record did. LEI `1595B203FYD4WDPJGJ55`: registration status from `ISSUED` to `LAPSED`, last update from 2026-11-12 to 2026-12-12. Two fields.

The chain reaction is complete: status changed → C5 (entity ACTIVE, registration LAPSED) starts firing → the record moves from outside the 172 into the 172 → any downstream that treats a warning as blocking turns it from usable to unusable. **A day earlier it was clean, a day later it is suspect, and not one rule changed.**

That is drift's real shape: not data collapsing, but **one record's meaning quietly changing** while every conclusion resting on it goes stale.

Two observations.

**First, drift is not "the data all changed"; it is "a small slice changes daily".** One record in 400, 0.25%. Extrapolated linearly, a quarter (about 90 days) accumulates to roughly **20%** — **that is the arithmetic behind "always discovered a quarter late"**, not a figure of speech. Each day looks like noise; a quarter is a fifth of the records.

**Second, and more dangerous: the totals look unchanged.** Still 400 records, still 400 pages, even the same LEI set. Only a field, a record, a constraint count moved. **If your monitoring watches totals, this day told it nothing.**

Which is exactly what chapter 6's counter cannot do: it catches "9 records disappeared", not "these records changed content". Drift needs a second check — **change rate per field**, not per record.

## Why drift is always discovered late

Three structural reasons, all visible in this chapter's numbers.

**One: reports care about distributions, not individuals.** 172 becoming 173 is a wobble on a flat trend line; behind it sits the one record somebody was discussing last week.

**Two: sampling averages drift away.** Watch 1% of records and a 0.25% daily change is 0.025 records in your sample — never visible.

**Three: the rules did not change, so nobody reran.** Most teams verify "the rule tests pass", not "the rule still produces the same conclusion on current data". The first is a unit test; the second is a regression test.

Three cheap countermeasures follow: write the batch fingerprint (appendix D's sha256) into every report; record change rates per field as well as totals; and whenever data refreshes with unchanged rules, rerun and diff the conclusions — **zero difference is a successful regression, non-zero is exactly what you needed to know.**

## Migration: three roads and their prices

The ontology goes from v1 (C1..C5) to v2 (adding a warning about missing registration numbers). All three roads work; they cost differently.

| Strategy | How | Cost | Risk |
|---|---|---|---|
| Full recompute | run v2 over everything | one full pass (0.9 ms for 400 records here) | history overwritten; "what did v1 say" becomes unanswerable |
| Incremental | keep v1 verdicts, apply only the new rule | just the new rule | when the delta rule is wrong, it is wrong **silently** |
| Dual version | store both verdicts | double storage (measured: **2.00×**) | every query must say which version it reads |

The measurement is slightly anticlimactic and entirely worth having:

- full recompute: admitted 216 / admitted_uncertain 184
- incremental: admitted 216 / admitted_uncertain 184
- **records where the two disagree: 0**

So for this v1→v2 migration, **incremental and full are equivalent**, and incremental cost one new rule's worth of work. Good news: **most migrations are arithmetic, not replay.**

## When incremental stops being equivalent

"Equivalent" has preconditions, and once broken, incremental fails quietly. Four conditions; any one of them forces a full recompute:

1. **The new rule reads a field that another part of the same release rewrote.** If the upgrade changes the normaliser and adds a rule that depends on its output, incremental computes on the old value.
2. **An existing rule's severity changed.** Promoting C5 from warning to error does not affect "newly violating records"; it affects the disposition of all 172 already-judged ones.
3. **Rules interact.** This book's five constraints are independent (chapter 2's 5×5 is the identity matrix), which is why the delta can be added. The moment a rule only means something when another holds, addition stops working.
4. **The distribution moved.** The easiest to miss: incremental assumes historical records still have the identity they had, while drift may already have changed their content.

These are not theoretical worries — they are **mechanically checkable**, which is exactly how the minimal migration script is written:

<!-- code: cbg/drift.py#apply_delta -->
```python
def apply_delta(r: dict, v1_state: str, new_verdicts: list) -> str:
    """The whole content of an incremental migration, in five lines.

    A rule that only *adds* a warning cannot overturn a refusal: a refused record stays
    refused, and everything else becomes uncertain. The moment a migration also changes an
    existing severity, or adds a constraint that reads a field another migration rewrote,
    this function stops being correct - which is why `migration()` below compares its
    output against a full recompute instead of trusting the reasoning.
    """
    if not new_verdicts:
        return v1_state
    return "refused" if v1_state == "refused" else "admitted_uncertain"
```

Note what that code does not do: **it does not verify itself.** The verification lives in the caller — every migration runs full and incremental side by side and compares verdicts record by record:

```text
$ python3 -m cbg.drift
records where the two disagree: 0
```

That zero is why the script is worth calling minimal: **it is small enough to be checked by a full recompute.** A migration script that cannot be checked, however elegant, only moves risk from compute time to some Monday three months out.

## Why the incremental error is silent

Of the three roads, only incremental can be wrong **without reporting anything**. A full recompute that is wrong shows up in the numbers (admitted suddenly drops); dual version cannot be wrong, only slow and expensive; incremental wrong leaves "a batch of verdicts that looks normal" with a few records over- or under-counted.

A concrete failure shape: suppose v2 not only adds C6 but also promotes C5 from warning to error — a very ordinary combination in one release. `apply_delta`'s rule is "refused stays refused, otherwise uncertain", and it **cannot see a severity change**. Full recompute would refuse the 172 C5 records; incremental marks them uncertain.

172 records, 43% of the batch, and incremental reports no error at all.

That is why this chapter's script treats full recompute as an **acceptance tool** rather than "the other implementation": incremental's legitimacy is established by one comparison, and it has to be re-established on every migration. Batch composition drifts, so yesterday's equivalence is not today's — that `ISSUED → LAPSED` record is the example: it changed one member of C5's hit set, and any incremental assumption resting on "the hit set is unchanged" leans a little further off true each day.

## Why dual version is expensive

Doubled storage is only the first line of the bill. The design work is the **read path**:

- every verdict carries `(ontology version, data batch)`;
- a query must pick a version, or explicitly ask for the diff;
- the default has to be chosen as a decision rather than a config value — defaulting to "latest" turns historical lookup into archaeology within six months.

This book's own arrangement is minimal: every run artefact (`runs/*/metrics.json`) records its `source` (data batch) and the constraints of the day, and every commit to `cbg/` can be located in the history. That is already enough to answer "which rules, on which batch, produced this conclusion", at near-zero cost.

Dual version is genuinely needed when the **verdicts themselves must be compared over time**: an audit asking "why did we refuse this supplier last month", a dispute asking "which rule applied then". In those settings 2.00× storage is not a cost, it is the evidence.

## What a quarter of drift does to metrics

This chapter observes one day. Extrapolating 0.25%/day to about 20% a quarter, three consequences are worth spelling out:

- **Counts creep up.** 172 → 173 is 0.58% in a day. After a quarter, the violation rate on the same population is visibly above its baseline, and **no rule changed**.
- **The set rotates.** One in, one out; the total looks stable while **which records** they are drifts. Any per-record follow-up ("we handled 60 of those 172") fails to reconcile by quarter end.
- **Recall's denominator moves.** Chapter 8's ground truth comes from registry-declared aliases, and aliases drift too. Recall moving 0.305 → 0.31 may be the data, not the algorithm improving.

So the claim is not "drift is scary". It is that **drift makes like-for-like comparison itself cost something**: you either pin the batch (this book's choice — the 2026-12-12 batch is committed to the repository) or recompute the baseline every time. Both work; what does not work is using fresh data without recomputing the baseline and then plotting two quarters as a trend.

## Where the version number goes

A migration can only be checked if "version" is a concrete object. This chapter's approach writes three identifiers together:

- **ontology version**: the constraint set in `schema.py` (C1..C5 → C1..C6), recorded in the report's metadata;
- **data batch**: `manifest.json`'s sha256 and golden-copy date (appendix D);
- **verdict batch**: which (ontology version × data batch) produced this judgement.

Miss any one and the conclusion cannot be traced. A report with only the ontology version cannot answer "did this rule behave the same on both batches"; one with only the data batch cannot answer "which rule refused this record".

And that is what dual version costs, precisely: making all three visible at once — 2.00× storage and one extra query parameter. Whether it pays depends on whether you have a situation that must answer "how did the machine judge this last month" — audit, dispute handling, model regression usually do.

## A counter-intuitive conclusion: compute is not the cost of migration

Every migration here costs milliseconds: a full recompute over 400 records is 0.9 ms, and incremental is one new rule. If "migration" meant a data-processing job, its cost would be approximately nothing.

The real cost sits in three things unrelated to compute.

**One, persuasion.** You must explain to people who read the old report why the same batch now shows 173 violations instead of 172. That explanation is usually a page and a signature.

**Two, the parallel window.** At the moment of the switch, old and new verdicts are both valid, and there must be a stated cut-over. Without one, six months later nobody can say which version a given report used.

**Three, the rollback.** If the new rule turns out wrong, you need to return to the old verdicts — and old verdicts only exist if they were stored before the migration. That is the real reason for dual version: **it is not for querying, it is for rolling back.**

Those three are what "most of the cost is hidden" means: none appears in any batch's runtime, all appear in one incident's postmortem.

## The decision table

| Question | If yes | If no |
|---|---|---|
| Does the new version **only add** rules, without changing existing severities? | incremental is viable (still needs one full comparison to accept it) | full recompute |
| Does the new rule depend on a field rewritten in the same release? | full recompute | incremental is viable |
| Do you need to answer "how was the historical verdict produced"? | dual version | single version |
| Has the data batch already drifted? | rerun the baseline first, then migrate | migrate directly |

The last row is the one most often skipped: **confirm the baseline has not drifted before discussing rule migration.** This chapter's 172 → 173 is the reminder — change rules and data on the same day and no later difference can be attributed (chapter 17's attribution stops working).

## One sentence

**Drift's cost is not in the data; it is that yesterday's conclusion stops holding while you believe it is the same batch.** Two numbers in this chapter pin it down: one field change per 400 records per day (about 20% after a quarter), and zero disagreements between incremental and full recomputation across one v1→v2 migration — the latter is good news, but it holds only when the change adds a rule, does not change severity, and no field was touched by the same batch, and those conditions have to be re-checked every time, because the data itself is moving.

## Run it yourself

```bash
python3 -m cbg.drift --fetch     # refetch batch B (network), then compare both batches
python3 -m cbg.drift             # compare the committed batches, offline
```

The artefacts land in `runs/13-drift/`: `batch-b.jsonl` (the second batch, CC0, committed), `metrics.json`, `report.md`. `verify.sh` runs the offline path, so CI cannot go red because somebody else's API wobbled.

## Exercises

**One, judgement.** Your team has not touched the rules in three months, yet the reported violation rate moved from 43% to 51%. Using this chapter's framework, what three things do you check first? If the batch is unchanged and the rules are unchanged, what is the third possibility?

**Two, hands-on.** Comment out the full-recompute line in `migration()`, leaving only incremental, and rerun. Then, in chapter 12's language, explain whether "0 disagreements" is still a true statement. If a team ran only incremental for a year, what would have to happen for them to discover that incremental had gone wrong?
