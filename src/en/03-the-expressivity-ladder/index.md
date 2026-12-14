<!-- status: draft -->

# Chapter 3　The Expressivity Ladder and What Each Rung Costs

> **Thesis**: From enums to SHACL, each rung buys a bounded amount of expressiveness and costs roughly double in operations. Most applications belong on rungs two through four.
>
> **Deliverable**: A ladder comparison table and a rung-selection tree, each rung carrying a real cost figure — including the counter-intuitive result that the higher rung is not the expensive one

## A comfortable assumption, and where it breaks

Engineering runs on a comfortable assumption: the stronger the constraint, the more it costs. Field checks are cheap, cross-field checks cost a little more, cross-record more still, version reasoning most of all. Plan by that assumption and you will do the cheap work first and defer the expensive part.

This chapter takes the assumption apart with measurements from the repository. The result: **climbing a rung is not automatically more expensive; what costs is per-value computation, and the genuinely expensive currency is not milliseconds but false refusals.** The first shows up in a profiler, the second only in an evaluation — which is why the book insists that a constraint carries an evaluation.

## Four rungs, defined by what a constraint must see

The rungs are not syntax levels. They are levels of **how much a constraint must be able to see before it can decide**:

| Rung | What it can see | The book's constraints | Status |
|---|---|---|---|
| R1 | one field | C1 type, C2 cardinality, C3 range | implemented |
| R2 | two fields of one record | C4 temporal, C5 cross-field | implemented |
| R3 | two records | identity (chapter 8) | implemented, in another layer |
| R4 | two versions of one record | drift and history (chapter 13) | not implemented |

R1 says the shortest thing: "is this value of this shape". R2 starts citing another column in the same row: "can these two fields hold at once". R3 has to step out of the row: "can these two records be one thing". R4 steps out of time: "compared with last time, what changed, and is it still the same record".

Each rung up lets you say a little more and cite context from further away, and it **moves the boundary of decidability**. R1 and R2 have their truth inside the record, so it can be hard-coded; R3 needs a hand-built positive set (chapter 8 built 239 of them); R4 needs a real version history — this repository does not have one.

This cuts differently from the industry ladder "enumeration → controlled vocabulary → JSON Schema → SHACL → OWL", and the two do not conflict: that one is about **syntax**, this one about **sight**. Adjacent rungs on the syntax ladder can have the same sight (JSON Schema and SHACL both do cross-field), while adjacent rungs here never share a syntax (inside-a-record and between-records have no common expression). Budget on the sight ladder; choose tools on the syntax ladder. The classic mistake in mixing them is standing up an OWL ecosystem "because cross-source alignment will come later", then running nothing but field checks for a year while maintaining a reasoner dependency.

## Measured: the higher rung is cheaper

`python3 -m cbg.minimal` prices the five constraints over 400 records, best of 20 passes:

- R1, three constraints: 24 lines, **0.913 ms**
- R2, two constraints: 22 lines, **0.209 ms**

R2 is more expressive and more than four times faster. The reason is visible immediately: inside R1, C1 alone costs 0.685 ms, while C2 costs 0.086 and C3 0.142. C1 computes the ISO 17442 check digits — a modulus and a character mapping for every LEI, 400 times.

So: **R1's cost comes not from sitting at field level but from computing on every value.** A field-level emptiness check (C2) is cheaper than a cross-field check (C5, 0.117 ms). Treating the ladder as a price list produces the wrong budget: the rung you expect to be dear is cheap, and the rung you expect to be cheap hides a full modulus pass.

This also explains something common in practice: a constraint layer that runs slowly is usually slow because one check is doing per-value work (checksums, backtracking regexes, character-by-character normalisation), not because it stands high on the ladder.

A word on how the numbers were taken: best of 20, not the mean. The question is what the check costs, not what the machine was doing meanwhile. They compare within one machine and only in order of magnitude across machines — but lines, firing counts and caught faults are identical everywhere, and those are what conclusions should cite.

## Output: cost and production are not aligned at all

Same experiment, production side:

- R1 fires **0 times** on the 400 real records and catches **24** of the 40 injected faults;
- R2 fires **172 times** on the real data and catches **16**.

R1 spends four times the compute and says nothing at all about real data, working only on synthetic faults; R2 spends a fifth of it, catches 43% of real records, and covers only 16 faults.

The two rungs serve different purposes. R1 is insurance against **broken data**: it being quiet today does not mean quiet next year, and the day it fires is usually the day an upstream export format changed. R2 is a probe for **data governance**: it fires daily, and the records it fires on force someone to decide whether they are a problem. Putting the two firing counts in one table and asking which is more useful is the wrong question.

## What R2 adds: one complete C5

Everything cross-field adds over field level is in this constraint. Fifteen lines, two directions, warning severity.

<!-- code: cbg/schema.py#c5_cross_field_status -->
```python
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
```

Both directions must be written. Only checking "ACTIVE + LAPSED" misses "INACTIVE + ISSUED", a combination with zero occurrences in the real data — **which is exactly why it is easy to omit**. A constraint that only fires on combinations already observed has a gap no test set will find.

The docstring's line about judgement is not decoration. What C5 catches is "the entity still trades but the registration was not renewed", a state 172 records are genuinely in. Making it an error refuses 43% of the batch; making it a warning lets each record continue carrying a flag. The price of this constraint is not milliseconds, it is that decision.

## One constraint, one judgement, no disposition

The docstring carries the other half of the chapter: a constraint records that something happened, never what should follow. The two actions live in different files — `schema.py` decides truth, `validate.py` decides response. Chapter 12 turns the four responses into a 16-cell matrix, and that matrix only exists because of the split: one violation can be refused, dropped, flagged or accepted, four different products at four different prices.

Had the constraint quietly repaired the value (LAPSED to ISSUED, or deleting the record), the four responses would become unmeasurable and nobody could answer what the record originally was. Half of a constraint's value comes from its **refusing to decide**.

## R3: the third rung costs a ground-truth set, not milliseconds

R3 asks whether two records are the same entity. It lives outside `schema.py` because its input is a pair, not a record.

It is also the only rung with no natural ceiling. R1 and R2 are finite — you have some number of fields and combinations and you can write them all. R3 is pairwise: 400 thousand records is 80 billion pairs. So in engineering it is never written as a full comparison; you generate candidates (blocking, prefix indexes, vector search) and judge within them. Chapter 8's 400 entities against 19,635 listing entries uses a candidate pool built on shared tokens, not a Cartesian product — which is why that chapter's precision cannot be read as production precision (appendix D states the limit).

The price chapter 8 paid is quantifiable: 239 mechanical positives (the registry's own declared aliases as ground truth), 300 negatives (150 of them sharing at least one token), and three generations of normalisation. The most instructive line is the per-alias-type breakdown: `jaccard_0.5_v3` reaches recall 0.602 on `TRADING_OR_OPERATING_NAME` (56/93), 0.362 on `PREVIOUS_LEGAL_NAME` (17/47), and **0.000** on `ALTERNATIVE_LANGUAGE_LEGAL_NAME` (0/99).

That zero is the rung's real price: **what you buy here depends entirely on how the ground truth is composed.** Ninety-nine cross-language aliases were not missed because the algorithm is wrong, but because jaccard has no shared tokens between two scripts. To buy anything real at this rung you need a fourth thing — translation or transliteration — which is neither a constraint nor a threshold.

## R4: the top rung is paid in false refusals

Version-level checking is not implemented here, but its price has been measured — chapter 19's second antipattern. Someone writes the natural-looking version rule: "the renewal date must follow the last update date". On the 400 real records it refuses **168, 42%**.

The data is not dirty: the renewal date follows the registration anniversary while the update date fires whenever something changes, so the two can legitimately invert. A rule that is obviously right about version semantics, applied to fields that carry no version semantics, refuses nearly half the batch.

That is the top rung's real price: **not slow computation, wrong judgement, at scale.** False refusals never appear in a profiler, only in an evaluation — and without one you will never learn you paid.

## Why not climb to the top on day one

A common argument: since cross-source alignment and historical reasoning are coming anyway, build the model at the top rung now and skip the migration. It holds for systems with little data and slow change. It does not hold here, for three reasons, all measurable.

**Ground truth.** R3 needs at least a couple of hundred positives to produce a usable number; R4 needs a real version history. Neither comes from writing code; both are collected. A model at a rung with no ground truth behind it yields exactly one thing: the appearance of completeness.

**False refusals.** R4's naive renewal rule refuses 42% of legal records. Such rules cost nothing to write and only surface afterwards — usually as a downstream team asking where a third of their suppliers went.

**The maintenance window.** R1 and R2 rules change two or three times a year; R3 thresholds need retuning per data source; R4's version semantics, once wrong, cost years to migrate. Put all three in one model file and the cheapest rung's changes get stuck behind the most expensive rung's review.

## Three currencies

| Currency | Where it shows | Who can afford it |
|---|---|---|
| Lines | code review | everyone (22 versus 24 lines, the difference is nothing) |
| Milliseconds | a profiler | everyone (0.2 and 0.9 ms are not a bottleneck) |
| False refusals | only an evaluation | only those who built a ground-truth set |

The first two make climbing look cheap; the third is the bill. That is the technical reason the book keeps arguing that an ontology can only be proven by evaluation: the expensive part of the ladder only becomes visible in that mirror.

## The selection tree

Ask in order; stop at the first yes:

1. Is it "is this value right"? → stop at R1.
2. Is it "two fields in one row must agree"? → stop at R2.
3. Is it "are these two records one thing"? → go to R3, but first prove you can produce at least 200 positives, or you cannot buy a usable number.
4. Is it "compared with the previous version"? → go to R4, but first prove the data really has versions and you can absorb refusals on the order of 40%.

Four noes mean you do not need a constraint. You need a document.

## One sentence to keep

**The ladder's price list is not set by the rung but by how much else you have to cite.** Cite one value and you pay milliseconds; cite another column and you pay a judgement (which is error, which is warning); cite another record and you pay a ground-truth set; cite history and you pay a version store and a 40% false-refusal risk. Before paying, ask whether the thing you are citing actually exists.

## Run it yourself

```bash
python3 -m cbg.minimal --out runs/2-minimal    # per-constraint lines, ms and firing counts
python3 -m cbg.entity_eval --quiet --out runs/8-entity-resolution   # the R3 numbers
```

## Exercises

**One, judgement.** Your system has 40 constraints averaging 0.5 ms, so a full pass costs 20 ms. You now want a cross-record uniqueness check estimated at 60 ms alone. Which rung is it on? Estimate its cost in each of the three currencies and say whether you would add it.

**Two, hands-on.** Change C4 (temporal) from warn to error, rerun `python3 -m cbg.run`, and note how admitted and refused change. Then change it back. Use those numbers to answer: C4 fires zero times on real data, so why is its severity still warning rather than nothing — what does severity mean for a constraint that never fires?
