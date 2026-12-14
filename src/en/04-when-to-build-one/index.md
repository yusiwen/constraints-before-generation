<!-- status: draft -->

# Chapter 4　Six Reasons and Three Refusals

> **Thesis**: Six conditions that justify an ontology and three that rule one out, written as a checklist a reader can use to refuse their own project before spending anything.
>
> **Deliverable**: A one-page checklist plus the record of using it to refuse two candidate projects

## What this chapter is about

Seven chapters have built a method. This one does the opposite: **refuse the project before you pay for it.**

That is hard not because the judgement is subtle but because the pressure runs the other way. A constraint looks cheap (it is a function), an ontology looks like a few tables, and adding a validation layer to a RAG service sounds like engineering hygiene. So almost nobody stops to ask whether the layer should exist at all — and by the time the answer is obvious, there are two thousand lines, three ontology versions, and a flag field nobody reads.

This chapter gives six criteria and three counter-criteria as a checklist, then takes the checklist to two candidate projects built from this book's own data, showing where each one fails and what it should shrink to.

## What "refuse" actually means

Refusing has three distinct outcomes, and conflating them wastes the exercise:

- **Don't build it**: the layer's benefit is below its cost, so drop the layer and use something dumber — manual checking, or nothing.
- **Shrink the scope**: the benefit holds in one area only; build it there and nowhere else.
- **Move it**: the layer belongs somewhere other than where you planned — in the database rather than the application, per chapter 12's four expressions.

The checklist judges "should this exist", but every refusal must land on one of those three. A verdict of "no" with no destination is worse than useless: the team cuts half the feature set and keeps the wrong half.

## The six criteria

All six must hold. Go in order; if one fails, stop reading the rest.

**One: the same entity appears in several places, written differently.** This is the only reason an identity layer exists. The test is not "do we have entities" but "how many places, how many spellings". The book's data gives an order of magnitude: 202 of 400 records carry non-ASCII names, 118 carry 240 alias rows, and 11 of 12 cross-source pairs connect only through an alias. If each entity appears once, spelled one way, the identity layer has nothing to do.

**Two: a stable identifier exists, or a declared relation does.** An LEI, a registration number, a tax ID, an internal key — or relations the registry states outright (previous name, other-language name, trading name). Having none is survivable, but know what it costs: the cross-source half of this book has no shared identifier at all, and the strongest available answer is "the same entity on the evidence available" (chapter 8).

**Three: at least two kinds of machine-checkable constraint exist.** Of type, cardinality, range, temporal and cross-field, at least two can be written as code, and the constraint must fire on errors you will actually meet. One kind is acceptable if it is the only thing you fear.

**Four: failures are observable.** Either you have labels, or you can construct faults, or at minimum you can say what a wrong answer looks like. Chapter 16's ablation works only because 40 faults can be generated and recomputed. If you cannot do that, you will not be able to show the layer helps once it is built.

**Five: a consumer reads the flags.** Is your downstream your own code with contract tests, or someone else's report, a BI tool reading tables directly, or an export leaving the building? Chapter 12's table is blunt: `mark_uncertain` is worth exactly what reading the flag is worth. Nobody reads it, and it equals `accept`.

**Six: there is an exit path.** You can take it out. Concretely: can this layer's data be dropped and rebuilt wholesale, and can the constraints be switched off while the system keeps running? Chapter 20 develops this.

## The three counter-criteria

A counter-criterion is a veto: if any one holds, do not build, regardless of how many of the six you satisfied.

**One: one-off work.** Extract a document once, load a dataset once, run an analysis once — cross-record consistency means nothing because nothing reads it twice. A script plus human checking costs an order of magnitude less than a layer.

**Two: a single source that already carries every constraint.** The book's 400 records are exactly this: LEI checksums, mandatory legal names, status enums, ordered dates, all guaranteed at issue. Four constraints fire zero times on real data, and the one that fires (C5) is fully contained in the source's own flag (182 ⊃ 172). **On this data a validation layer returns zero benefit at non-zero cost.**

**Three: no consumer can act on a flag, and no human absorbs a refusal.** Flagged rows reach nobody who reads them and trigger no review; refused rows have nobody to handle them. Then the only user of the layer is a report that wants to look rigorous.

The three share a shape: **the layer's output has no recipient.** Criteria one to four ask whether the layer can be built; the counter-criteria ask who will use it once it is.

## The card

Nine conditions, fillable. Do not score it — tick it, and stop at the first counter-criterion that holds.

```yaml
project: <name>
scope: <what this layer is responsible for, one line>
# counter-criteria: any true means stop; criteria no longer matter
anti:
  one_off_task: false          # nothing reads it twice
  single_source_closed: false  # one source, already carries every constraint
  no_consumer_for_flags: false # nobody reads flags, nobody absorbs refusals
criteria:
  multi_occurrence: false      # same entity, several places, several spellings
  identifier_or_declared: false # an identifier, or a registry-declared relation
  two_constraint_kinds: false  # at least two kinds writable as code
  observable_failure: false    # labels, or constructible faults, or a named wrong shape
  consumer_reads_flags: false  # downstream honours flags, under contract
  exit_path: false             # removable, data rebuildable
verdict: <don't build | shrink scope | move it | build>
evidence:
  - <one recomputable artefact per tick: path, command, number>
```

`evidence` is the only thing on the card that resists self-deception. Tick `multi_occurrence` without a count of places and spellings and you have not ticked it; tick `observable_failure` without being able to say where faults come from and chapter 16 tells you the consequence — you will get a table where all 40 faults are blocked, and that is not evidence.

## Using it on two candidates

Both candidates below are built from the same data this book uses, not from a client engagement — real rejected projects are not mine to publish, and this data can be recomputed, so it makes the demonstration checkable. Both look attractive. Both get refused, for different reasons.

**Candidate one: a legal-entity master data service.** An internal service that answers "give me the canonical name, aliases, status and address of any company" over the 400 GLEIF records, for several internal systems to call.

Through the criteria: one holds (118 records with aliases, 202 non-ASCII); two holds (LEIs); three holds (five constraint kinds); four holds (the source publishes a conformity flag and verification levels to check against); five holds (internal service, our own code); six holds (the data can be rebuilt from scratch).

All six pass — and **counter-criterion two holds**: one source, already carrying every constraint. Four constraints fire zero times on real data, and the only one that fires, C5, is fully contained in the source's own flag. The verdict: do not build.

What it shrinks to: not a "validation layer" but a **read-only entity directory** — keep the alias structure and the verification level, drop the checksum layer the source already applied, and the cost falls from "a service plus five constraints plus a policy" to "one sync plus two indexes". That is not a claim that validation is worthless; it is a claim that its marginal value on this data is zero — and the counter-criterion's premise disappears the day a second source arrives.

**Candidate two: a cross-source consistency list.** Align OFAC's 19,635 entries against the 400 GLEIF records and publish "this entity here is that entity there", for compliance screening.

Through the criteria: one holds (12 pairs, 11 through aliases); two **fails** — no shared identifier, only names and addresses; three holds; four **fails** — cross-source ground truth cannot be obtained mechanically (chapter 8: OFAC has neither LEI nor registration number, and the human round was not run because the annotator could not execute the rubric); five holds; six holds.

Two criteria fail, and criterion four's failure is fatal: **no ground truth means no evaluation, and no evaluation means no way to show this beats a human with a search box.** Verdict: do not build, as a cross-source alignment.

What it shrinks to: **single-source alias resolution** — the 239 relations GLEIF itself declares, with precision 1.000 and recall 0.305 (chapter 8). That is measurable, recomputable and deliverable. The cross-source half degrades to candidate generation, handed to human review, with no accuracy claim attached.

## The order of the criteria is not arbitrary

The six run in order because their cost of checking rises while their power to veto falls:

- Criterion one is the cheapest (count how many places an entity appears) and the most often skipped — many teams start from "we are adding RAG".
- Criterion four is the most expensive (you must be able to construct faults) and vetoes the most projects. The 40 faults here took half a day, and they also decide whether chapter 16 can exist at all.

The most common real failure is not "built it with none of the six"; it is **the first three hold and nobody checks the last three.** The layer gets built, finished, shipped — and then it turns out nobody reads the flags, there is no exit path, and nobody can say what a wrong answer looks like. Chapters 12, 17 and 20 each give that a section, precisely because the questions are almost never asked while building.

## Three ways the card gets misused

A card is worth what its use is worth. Three misuses dominate.

**Scored like a rubric.** Seven of nine hold, 78%, therefore build. That converts a veto system into a weighted average — and the counter-criteria exist precisely because they cannot be offset: with one closed source, criteria one, two and three all holding still multiply zero benefit by something.

**Ticked once and filed.** The criteria change. Candidate one is refused today by counter-criterion two; add a second source and that premise disappears. Candidate two is refused today for want of ground truth; find an annotator who knows the domain and it may hold. Refill the card whenever the scope changes, not once at kickoff.

**Applied to other people's proposals only.** The most common of the three. Reviewing someone else's design, all nine get examined; reviewing "we should also add a validation layer", the reviewer jumps to "criterion three holds, build". The defence is the `evidence` section: it is hardest to fake on your own card.

## One misconception about criterion three

"More constraints is better" is natural and wrong. Of the five kinds, exactly one fires on this data (C5, 172 rows), and that one is fully covered by a source flag. Adding two more kinds does not raise the benefit; it raises maintenance and collateral damage.

Criterion three asks for **at least two**, not "as many as possible". Two means you cover at least one "this value cannot be legal" and one "this value may be legal but a human should look" — which is what gives chapter 12's error/warn split actual content. How many beyond two depends on where your data sources break.

## Chapter summary

1. Refusing has three outcomes — don't build, shrink the scope, move it. A verdict with no destination is not a verdict.
2. The six criteria are ordered by checking cost; criterion one takes minutes, criterion four takes a day, and it vetoes the most.
3. The three counter-criteria are vetoes, and they all mean "the output has no recipient".
4. The `evidence` block is the card's only anti-self-deception mechanism: every tick carries a recomputable artefact.
5. Both candidates built from this data are refused — one for a closed single source (shrink to a read-only directory), one for unobtainable cross-source truth (shrink to single-source alias resolution).

## Exercises

**Judgement.** Give candidate one a second data source (say another country's company register). Does counter-criterion two still hold? Write down what changes, and which criterion becomes the most expensive afterwards.

**Hands-on.** Run the card on a project you actually have. Write the verdict as one of the three outcomes, and put a source in `evidence` for every tick. If you cannot source a tick, remove it — and watch the answer change.
