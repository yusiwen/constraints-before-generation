<!-- status: draft -->

# Chapter 17　Proving the Output Is Controlled

> **Thesis**: Constraint-violation rate, extraction accuracy, alignment accuracy, refusal rate, and a taxonomy that attributes each failure to the model, the ontology, or the data.
>
> **Deliverable**: An attribution taxonomy and one complete evaluation report

## What this chapter is about

Chapter 16 asked whether the layer was worth building. This chapter asks a different question: **what is it actually doing right now.** "Controlled output" does not mean correct output. It means the range, the boundaries and the failure modes have been measured, and someone else can recompute the numbers.

One number is not enough, and four numbers are not enough either — each must carry its denominator, and **numbers with different denominators must never be merged.** This chapter fixes the definition and denominator of four metrics, gives a taxonomy that sorts failures into four bins, and assembles both into a report you could hand over.

All of the numbers come from one command:

(Environment and expected numbers: appendix F.)

```bash
python3 -m cbg.attribution --out runs/17-attribution
```

## Four metrics, each with its denominator

| metric | definition | denominator | this round |
|---|---|---|---|
| violation rate | records with at least one violation / records | real records | **172 / 400 = 0.43**, all warn-level |
| refusal rate | records refused / records | real records | **0 / 400** |
| extraction accuracy | correct fields / extracted fields | labelled sample | structural loss **9/400 = 0.0225**; model loss **not measured** (see below) |
| alignment accuracy | precision and recall | a stated gold set | precision **1.000**, recall **0.305** (239 alias pairs) |

One of the four is empty, and it has to be explained or a reader will treat it as either zero or a hundred.

**Extraction accuracy is half filled, and the half has to be named.** Now that chapter 11 exists, the structural loss is measurable: the same 400 records rendered as bare-comma CSV and read back lose **9 records and 45 fields (2.25%)**, because 9 legal names contain a comma. That half has nothing to do with the model — it comes from the format choice, and any model inherits it.

The other half is still blank: this apparatus has no model stage, so "the model misread the company name" cannot occur. The two losses **multiply** rather than add: a 98% model on a 97.75% structure yields 95.8%, not 99.75%. Reporting a parser's correctness as extraction accuracy produces a flattering number near 1.0 with no information in it.

**Alignment accuracy is narrow too.** The 1.000 / 0.305 comes from 239 alias pairs **the registry itself states**, which makes it alias resolution; cross-source alignment has no mechanically available ground truth on this data (chapter 8 covers why). So the number cannot be quoted as "entity resolution accuracy is 100%". That would stretch a narrow measurement over a wide claim.

**The violation rate and the refusal rate must appear together.** The first says 172 records are disputed; the second says none of them were blocked. Together they tell a reader the system's current posture: admit everything and mark the disputes, not "everything is correct".

## Three ways to misread a denominator

Chapter 16 said the two denominators must not be merged. Here they become three specific misreadings, common enough to be worth listing.

**One: carrying the injected-fault denominator onto real data.** "40 of 40 faults blocked" reads like production is blocking things. On real data the number is zero refusals. The two denominators (40 faults, 400 records) point at different facts: the first measures capability, the second measures the current state.

**Two: merging warn and error into one violation rate.** All 172 are warnings; not one is an error. Merged, "43% violation rate" sounds like four records in ten are broken. Reported separately, it turns out all 43% fall in the "a human should look" class, and the count of genuinely unacceptable errors is zero.

**Three: counting records instead of faults.** In the ablation, 40 faults land on 40 records, which is 10% by record and 100% by fault. Same numbers, two framings: one is reassuring, the other prompts action.

What the three share: none of them is arithmetic. All three omit the denominator. So the rule for this report is that every number carries one, written `172/400` rather than `43%`.

## Attribution: four bins, tried in order

Metrics say how imperfect the system is; attribution says what to fix. Four bins, tried in order:

1. **Data** — the source is like this and the system handled it correctly (or no handling could be correct).
2. **Ontology** — the contract does not represent a distinction the case needs (alias kind, fund level, name period, verification level).
3. **Implementation** — the contract is right and the code does not honour it (normaliser, checksum, cardinality, flag handling).
4. **Model** — an LLM stage produced something the contract can neither constrain nor verify.

The order is not a preference. Attribution drifts toward "the model got it wrong", because that is the cheapest explanation to accept and the hardest to disprove. So the cheap checks run first: is the input like this (data) → does the contract cover it (ontology) → does the code follow the contract (implementation) → only what remains can belong to the model.

The 30 bad samples sort as follows:

| attribution | n | typical samples |
|---|---|---|
| data | 7 | RU lapse rate 75/100, the 168 inverted renewal dates, 22 self-supplied records |
| ontology | **17** | 8 cross-source pairs, 6 level/alias confusions, 3 coverage limits |
| implementation | 6 | IBAN-style checksum, empty-string normalisation, cardinality written 1..1 |
| model | **0** | — there is no model stage in this apparatus |

Three readings of that table. First, ontology takes the majority (17/30), which is the book's claim: most failures are not code bugs but a missing distinction. Second, the model bin is zero, and **that zero is a gap, not a verdict.** It does not say models are fine; it says this apparatus has no model in it. Put the same rubric on a pipeline with an LLM stage and the fourth bin earns its place. Third, seven data-attributed failures (23%) are not fixed by changing the system but by changing the criterion — treating them as errors damages legal records.

Now look at **how many chapters each bin touches**, from the same artefact:

| attribution | chapters touched |
|---|---|
| ontology | 1, 2, 3, 8, 9, 12, 13, 14, 16, 17 — ten chapters |
| implementation | 1, 2, 6, 8, 12, 16, 17 — seven |
| data | 1, 8, 12, 14, 16, 17 — six |

A failure that touches one chapter is usually a bug. One that touches ten is a missing distinction. The ontology bin's spread across ten chapters is itself evidence that the gap sits in the model layer, not in some module.

Walk one sample through the rubric and the order proves its worth. `B-ALIAS-SHARE` states that 11 of the 12 cross-source pairs connect only through an alias.

Step one, data: are the two names different in the source? Yes — a Russian legal name and an English alias are different strings, and the source says so. So it cannot be attributed to data; the data is not wrong, it just does not cooperate.

Step two, ontology: does the contract express which kind of relation an alias is? No. Aliases are stored as a bag of synonyms, with `PREVIOUS_LEGAL_NAME` and `ALTERNATIVE_LANGUAGE_LEGAL_NAME` mixed together. This is where it lands.

Step three, implementation: does the code follow the contract? It does — normalisation runs as designed, and matching really does look at names only. Not implementation.

Step four: no model involved, skipped.

The verdict is ontology, and it can be checked: open the 118 records carrying aliases in `data/case/lei.jsonl` and the type field is there while the system ignores it. **That is the value of attribution — it yields a conclusion someone else can overturn, not a vague "something may be off".**

The counterexample is more instructive. `A-EMPTY-NORM` (91 names collapsed to the empty string) through the same four steps: data is fine, because Cyrillic names are a fact → the contract is fine, nothing required dropping characters → the implementation is wrong, because the normaliser discards them on purpose. Implementation. Had that one been filed under ontology, chapter 8's argument would have become "our ontology design is bad", when the actual cause is one regular expression. A defect that takes an afternoon to fix would have been sold as an architectural flaw, and the team would have gone off to rewrite the architecture.

## What an evaluation report needs

Assembled, a report you could hand over has seven sections, and the order matters:

1. **Scope** — where the data came from, how it was sampled, its licence, when the run happened, the commit hash. Without this section nothing downstream is reproducible.
2. **Denominator table** — one row per metric, with numerator, denominator and unit.
3. **Current values** — violation rate, refusal rate, extraction accuracy, alignment accuracy; anything unmeasured says so and why.
4. **Ablation** — the two arms and their difference, written to chapter 16's six-step protocol.
5. **Attribution** — four counts, chapters touched, and a sample id for each bin.
6. **Failure list** — reproduction command and assertion per row.
7. **Not measured, and not measurable** — what this round did not measure, and why. This is the section most likely to be deleted, and deleting it turns the report into advertising.

Sections two and seven are what separate this from a weekly status update. A status update says "violation rate 43%, down from last week". An evaluation report says "172/400, all warnings, zero errors, unmeasured items in section seven".

## The refusal rate is only meaningful in pairs

Of the four metrics, the refusal rate is the easiest to fool with a single number.

Report it alone and it gets optimised into one of two bad states: raise the threshold until everything questionable is refused (recall collapses, the number looks great), or refuse nothing at all (everything proceeds, the number also looks great). So it always appears as a pair:

| | should refuse | should not refuse |
|---|---|---|
| **refused** | correct refusal | **false refusal** (legal entities damaged, complaints, human cleanup) |
| **not refused** | **missed** (bad rows enter storage and poison everything downstream) | correct admission |

Filling the table from this round: of 400 real records, 0 refused and 172 flagged, so the "refused" row is empty; and the "should refuse" column is empty too, because all 172 are warnings, which by the criterion must not be refused. **The table is empty precisely because it honestly reflects a round with no decidable refusals.** An empty table is more useful than a filled one that is wrong.

The injected side fills half of it: 24 error-level faults were refused (24 correct refusals), 16 warn-level faults were flagged (neither refused nor refusable), and nothing was missed. But that 24 is a **constructed** denominator and cannot be read as production refusal capability — which is misreading one.

## Three readers, and they do not read the same sections

One report, three audiences, almost no overlap in what they want:

- **Engineers** want sections 4 and 6: the ablation difference and the reproduction commands. A summary of metrics is useless to them; they want something they can run.
- **Compliance** wants 1, 2 and 7: data provenance and licence, every denominator, every unmeasured item. They do not care how recall is computed; they care whether the number can be audited.
- **Product** wants 3 and 5: the current posture (admit everything, flag it) and which bin the failures concentrate in. They use it to decide where to put people next.

The way to serve all three at once is not to write more, it is to **fix the seven sections** so each reader knows which three are theirs. That is also why appendix C's template exists: a template cannot make the content right, but it can stop section seven from being quietly deleted.

## One run is not a trend

Last trap: this chapter's 0.43 comes from one run, one 400-record slice, one seed. It describes this data today and says nothing about direction.

Three comparisons do not hold without extra work:

- **Week over week** — this slice is a fixed jurisdictional sample. Resample by time next week and the denominator moves, so 0.43 and the new number are not comparable.
- **Before and after a model swap** — there is no model stage, so swapping models cannot move 0.43. To see a model's effect you must first wire the pipeline in chapter 11.
- **Before and after a source swap** — change the source and the constraint firing rate jumps from near zero to dozens of rows. That is not the system getting worse; it is the new source no longer guaranteeing those four properties.

To report a trend you must pin the slice, the seed and the criterion, and write all three into section one. Without that, "43% this week, 41% last week" carries less information than "172/400 this week", because it implies a comparability that does not exist.

## Key implementation: a new class cannot silently default to a bin

The easiest way to break attribution is for tomorrow's bad sample to arrive with no bin assigned and quietly count toward an existing one. Four of the twelve lines below prevent that.

<!-- code: cbg/attribution.py#load_samples -->
```python
def load_samples() -> list[dict]:
    path = ROOT / "bad_samples" / "samples.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    unknown = sorted({r["class"] for r in rows} - set(CLASS_TO_ATTRIBUTION))
    if unknown:
        raise SystemExit(
            f"classes with no attribution: {unknown}. Add them to the rubric; do not "
            "let a new class default to a category."
        )
    for r in rows:
        r["attribution"] = CLASS_TO_ATTRIBUTION[r["class"]]
    return rows
```

`unknown = sorted(...)` finds classes with no attribution; if any exist the script exits, and the message tells the next person what to do. That is an assertion rather than a convention — conventions get forgotten, assertions turn the build red.

Then the last line: attribution is a rule over **classes**, not a per-sample judgement. Per-sample judgement means re-arguing the taxonomy for every new sample; a rule means the argument happens once, when a class is added.

## Chapter summary

1. Four metrics, each with a denominator: violation 172/400, refusal 0/400, alignment 1.000/0.305 on 239 alias pairs, extraction unmeasured with the reason stated.
2. A narrow number must not carry a wide claim: alias-resolution 1.000 is not entity-resolution 1.000, and certainly not cross-source accuracy.
3. Attribution runs data → ontology → implementation → model, in that order, so it cannot drift toward the model.
4. The 30 bad samples split 7 / 17 / 6 / 0; the ontology bin spans ten chapters, and the model bin is a gap rather than a finding.
5. The refusal rate must be reported against "should have refused and did not", or it will be optimised into a recall collapse or into nothing at all.

## Exercises

**Judgement.** Suppose the report gained a single "overall accuracy" field averaging the four metrics. What disappears in the average, and who would use that number to decide what?

**Hands-on.** Add a fifth rule to `cbg/attribution.py` for "the source lacks a required field", and try it on samples A-RENEWAL and A-ENTITY-SUPPLIED: do they belong to data or ontology? Write the decision into the comment next to `CLASS_TO_ATTRIBUTION`, then answer: if these two were binned wrongly, which chapter's argument gets weaker?
