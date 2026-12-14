<!-- status: draft -->

# Chapter 19　Five Ways It Makes Things Worse

> **Thesis**: Five shapes of an ontology that makes the system worse, each with a minimal reproduction and an exit plan. This chapter pays the debt the earlier ones incur.
>
> **Deliverable**: Five minimal reproductions

## What this chapter is about

Eighteen chapters have argued how to build the layer and how to prove it helps. This one does the opposite: **what it looks like when the build goes wrong.**

It needs its own chapter because this method's failures are quiet. A mis-written constraint still runs. A constraint written too wide makes the report look better. An unjudgeable gold set still produces a number. All five shapes below actually occurred inside this book's apparatus, each reproduces in one command, and each looked entirely normal at the time.

(Environment and expected numbers: appendix F.)

```bash
python3 -m cbg.antipatterns --out runs/19-antipatterns
```

Each section follows the same structure: **shape → minimal reproduction (real numbers) → early signal → exit plan.** The signal and the exit matter more than the shape: you will read the shape once, and the signal is what saves you later.

## One: the illusion of completeness

**Shape.** Five constraints cover five fault kinds; all 40 injected faults are caught, none slips through. That result gets written down as "the constraint layer is complete", and thinking stops there.

**Reproduction.** The command's first group of numbers is 40 written faults, 40 caught. The second group is faults nobody anticipated: replace each record's legal name with **another real company's** name, along with that company's LEI and registration number, so every format check still passes. That is 227 records, and **0 are caught**.

The third number is the point. All 227 look exactly like good records in storage: checksum valid, name non-empty, country in the enum, dates ordered, statuses consistent. They are format-legal and semantically wrong, and all five constraints act on format.

**Signal.** The fault set and the constraint set were written by the same person from the same list, and "everything caught" happened on the first run. **A 100% result usually means the test was written from the implementation.**

**Exit.** Keep a class of faults the current constraints are guaranteed to miss (here: 227 renamed records) in the fault set permanently, and before adding any constraint ask whether it catches that class. If it cannot, hang it on the next layer (chapter 8's matcher) instead of forcing it into the constraint layer.

This is also why such samples outnumber the written ones: the constraint layer targets **format**, while what actually hurts in production is **semantics**. Merge the two and coverage looks excellent, because you are counting the questions you know how to answer.

## Two: collateral damage

**Shape.** A rule that is correct in principle condemns legal records once deployed. The condemned rows do not error; they disappear, or they enter a review queue nobody reads — which is the same as disappearing.

**Reproduction.** Promote C5 (entity ACTIVE with a lapsed registration) from warn to error: **172/400 refused, 43%**. Then add a rule that looks even more correct, "the renewal deadline must follow the last update": **168/400 refused, 42%**.

The two rules produce nearly the same casualty count for the same reason: both treat "expired and not renewed" as an error. In this data 168 records really are past their renewal deadline. That is a registration state, not a data defect.

**Signal.** The refusal rate jumps from zero to forty percent with no change at the source. A subtler one: **the review queue doubles in a week**, because someone tightened warns to errors to "improve quality".

**Exit.** Put the rule back to warn, and add a hard policy: any error-level rule whose refusal rate exceeds 5% is automatically downgraded and alarms. That is not theoretical insurance — chapter 12's table already priced it. `refuse` and `mark_uncertain` differ by one field in the counters and by 172 companies' visibility in the business.

## Three: two denominators

**Shape.** One system, two reports, both true, opposite conclusions. In the review meeting each side holds one and neither can be refuted, because neither is arithmetically wrong.

**Reproduction.** The third group of numbers: "40/40 faults blocked" and "0/400 refused on real data, 172 flagged" hold simultaneously. Switch the unit and a third statement appears: 40 faults are **10%** of 400 records — the same experiment is 100% interception by fault and 10% impact by record.

All three are true. The first makes the system sound like it blocks things, the second like it does nothing, the third like the impact is small. Chapter 16 spends a chapter on this; here it is compressed into one reproducible line.

**Signal.** A percentage appears with no denominator; or two quarters of "interception rate" that are not comparable get plotted on one line.

**Exit.** Force every number to be written as `numerator/denominator`. That sounds like formalism and it blocks all three misreadings, because writing `40/40` next to `0/400` leaves the misreading nowhere to stand.

## Four: infrastructure failing silently

**Shape.** Normalisers, checksums, ordering — the plumbing — break with a symptom of "nothing found" rather than an error. And "nothing found" is indistinguishable from "nothing there" in the business.

**Reproduction.** The fourth group: v1 normalisation collapses **91** names to the empty string; v3 collapses **0**. What matters is what would have happened: if the other side contained one name that normalises to empty, all 91 records would **match it at once** — a silent, system-wide false positive. Measured on the other side: 0 such names. So nothing happened, **by luck rather than design**.

The same family has a second case, from chapter 12: the first C1 validated LEIs with IBAN's mod-97 rotation and refused all 400. "Everything refused" looks exactly like "the data is entirely broken" on a dashboard, and finding it took a full round.

**Signal.** A jump in the empty-result rate, or a field distribution collapsing — 91 empty strings put a spike at "empty" in that field's histogram. Both signals require monitoring distributions, not just error rates.

**Exit.** Two assertions on the normaliser: no name may normalise to empty unless the input was empty, and the character mapping must be printable. The second is more useful than the first, because it lets you see "й → и" rather than only the empty result.

## Five: the gold set decides the conclusion

**Shape.** The hardest to admit: the evaluation itself is untrustworthy, and on a report it looks identical to a trustworthy one.

**Reproduction.** The fifth group, one matcher (normalised literal equality), the same 60 candidate pairs:

- against the human labels (rater A): precision **1.000**, recall **0.0833** (one of twelve recovered);
- against a gold set copied from the matcher's own output: precision **1.000**, recall **1.000**.

Same code, same data, different labels. **Copy the matcher's output into the gold set and any matcher scores perfectly** — the cheapest demonstration here, and the easiest accident to have in a real project (evaluating the system on samples the system produced).

**Signal.** Precision of exactly 1.000; or agreement between annotator and matcher higher than agreement between two annotators; or a gold set with no "looks similar but is different" negatives.

**Exit.** Three hard requirements: truth must come from outside the system (registry statements, human labels, an external standard); keep at least one class of hard negatives; state the gold set's provenance and size in the report. This book's mechanical gold set satisfies the first two (registry statements plus 150 hard negatives) and the third is written into appendix D.

One thing must be said here too: the 60-pair **human** round never ran — the annotator (me) did not know the domain and could not read Russian, so the rubric could not be executed. That is itself a variant of this antipattern: **the cost of a gold set is not labelling, it is finding someone who can judge.** An unjudgeable gold set is more dangerous than none, because it still produces numbers.

## They rarely appear alone

In practice these five stack, two at a time, and the stacked symptom points somewhere other than the cause. Three combinations dominate.

**Infrastructure failure plus an unjudgeable gold set.** Normalisation turns 91 names into empty strings and matching recall collapses; you check the evaluation, and the gold set is copied from the matcher, so it reports recall 1.000. Your conclusion: "the matcher is fine, the data will not cooperate". The real cause is those 91 empties. **The two antipatterns cover for each other**, which is what makes this the hardest to find.

**Completeness illusion plus collateral damage.** To keep "nothing slipped through" at zero you keep tightening constraints. Each tightening catches a few more written faults and improves the report, while the refusal rate creeps from zero toward forty percent. Together they produce exactly "metrics improve, system degrades".

**Two denominators plus collateral damage.** Once the refusal rate rises, changing the denominator to "error-level only" brings the chart back down. That needs no code change, only one line in a GROUP BY — I have seen this more times than I can count, and it has no technical difficulty at all.

The lesson of the combinations: **a single antipattern can be caught by experience; a combination must be caught by a required field**, because the symptom lands on a third metric (say "recall is low") while the causes sit on two other chains. That is why the table below is nothing but formatting rules — formatting does not depend on which one you happened to think of.

## The shared shape

Look back and the five share one property: **none of them errors.**

The completeness illusion produces a beautiful coverage table. Collateral damage produces a smooth refusal curve. Two denominators produce two correct reports. Infrastructure failure produces "no match". An unjudgeable gold set produces a set of precise numbers.

So detection cannot rely on noticing. It relies on **putting something in the process that makes the failure visible in advance**:

| antipattern | what to embed |
|---|---|
| completeness illusion | a class of faults the constraints must miss, kept in the set permanently |
| collateral damage | error-level refusal rate above 5% triggers downgrade and alarm |
| two denominators | every number written as numerator/denominator |
| infrastructure failure | no name may normalise to empty; printable character mapping |
| unjudgeable gold set | provenance and size in the report; hard negatives retained |

None of the five needs a new tool. They are all formatting requirements, which is this chapter's conclusion: **the method's reliability does not come from cleverer checks, it comes from fields you are not allowed to omit.**

## Why this chapter comes last

It sits at the end of the book's arc not because it is the hardest but because **it is only legible after the rest.**

Without chapter 16's ablation, "completeness illusion" reads as somebody else's problem. Without chapter 12's table, "43% collateral damage" is just a number. The five hit as hard as they do only because you once believed the opposite — so they have to arrive after belief, or they are five platitudes.

That is also why I would not put this chapter in front of the book. It reads fast and changes no decisions. What changes decisions is running the 227/0 yourself and remembering the week you reported "100% coverage".

## Key implementation: two counts, one of them counterfactual

The two numbers in this section come from different places: one is an observation, the other a counterfactual. Confusing them turns luck into design.

<!-- code: cbg/antipatterns.py#s4_silent_infra -->
```python
def s4_silent_infra(records: list[dict], listings: list[dict]) -> dict:
    """The empty string, and the ordering bug, both look like 'no result'."""
    empty_v1 = sum(1 for r in records if normalize_name(r["legalName"]) == "")
    empty_v3 = sum(1 for r in records if normalize_v3(r["legalName"]) == "")
    # If the other side had a single empty name, every empty record would match it.
    collided = sum(
        1
        for r in records
        if normalize_name(r["legalName"]) == "" and normalize_name("") == ""
    )
    empty_listing_names = sum(1 for l in listings if normalize_name(l["name"]) == "")
    return {
        "records": len(records),
        "empty_after_v1": empty_v1,
        "empty_after_v3": empty_v3,
        "records_that_would_match_a_single_empty_listing": collided,
        "listings_with_empty_normalised_name": empty_listing_names,
        "reading": "v1 turns 91 names into the empty string; the only reason that "
        "did not become 91 false matches is that the other side happens to contain "
        "no empty name. Safety by coincidence does not survive the next source.",
    }
```

`empty_v1` and `empty_v3` are observations: 91 and 0, straight from the data. `collided` is a counterfactual — how many records would match if the other side contained one name that normalises to empty. That number can never appear in a "current state" report, and it is the only basis for judging whether this normaliser is safe.

`empty_listing_names` is the actual count on the other side, zero this round, and it is what kept the counterfactual from becoming a fact. Only the three together make the statement complete: **91 is a defect, 0 hits is luck, and luck does not carry over to the next source.**

`normalize_name("") == ""` is always true, and it sits there not as a check but so a reader can see the "empty matches empty" path. Useful while debugging, deletable in production — kept here because this section is about that path.

## Chapter summary

1. Completeness illusion: 40 written faults all caught, 227 unanticipated ones not caught at all; a 100% score usually means the test was written from the implementation.
2. Collateral damage: C5 as error refuses 43%, the renewal rule 42%, and both treat facts as defects.
3. Two denominators: 40/40 and 0/400 both hold, and so does the third reading, 10%; all three are true.
4. Infrastructure failing silently: 91 names become empty strings, and only the other side's accidental lack of an empty name prevented a system-wide false match.
5. The gold set decides the conclusion: the same matcher recalls 0.083 against external labels and 1.000 against its own output; an unjudgeable gold set is worse than none.

## Exercises

**Judgement.** Which three of the five can all hold inside one weekly report without anyone noticing? Name them, and give one formatting requirement that would expose them immediately.

**Hands-on.** Add a sixth reproduction to `cbg/antipatterns.py` for "the consumer ignores the flag": treat `admitted_uncertain` as `admitted` at query time, simulating a consumer that never reads it. Then answer what, if anything, still differs from a system configured with `accept` — and if nothing does, what chapter 12's table needs to change.
