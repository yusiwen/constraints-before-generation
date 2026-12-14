<!-- status: draft -->

# Chapter 7　Building the Ontology with a Model

> **Thesis**: A model is a candidate generator and a ranker, not an arbiter. The generate-rank-verify pipeline, plus the six systematic biases of model-authored ontologies.
>
> **Deliverable**: Pipeline skeleton code and a mechanical detection method for each of the six biases — every one of which can fail on a number

## What this chapter cannot measure

Inside the phrase "build the ontology with a model", the model's output is the one thing this chapter cannot measure: there is no model client in this repository, so any transcript of model-generated rules would be invented.

So the chapter asks a different question and measures the half that is measurable: **suppose the model hands you 12 candidate rules — how do you decide which ones are usable?** That question has nothing to do with the model and everything to do with the data, and it is the step the whole pipeline repeats and the step most easily faked.

The candidates themselves are a hand-written fixture (the `CANDIDATES` list in `cbg/builder_gate.py`), shaped like what a model produces: short, plausible, and wrong in six characteristic ways. The artefact says so too — **passing off invented model dialogue as evidence is exactly what this book argues against.**

## A three-stage pipeline, only one stage of which is mechanical

| Stage | Who | Input | Output | Measurable |
|---|---|---|---|---|
| generate | the model | table shapes, samples, business description | 12 candidate rules | no (no model client) |
| rank | the model | the candidate list | ordered by "probably useful" | no (same) |
| verify | code | each candidate + 400 real records | admit / review / reject | **yes** |

The third stage takes "one rule plus a batch of data" and returns a verdict. Its implementation here is six detectors, one per systematic bias of model-authored ontologies:

| Bias | Detector | Criterion | Rejected this round |
|---|---|---|---|
| vacuous | vacuous | fires zero times on real data | 3 |
| constant in disguise | rare | fires on only 1–2 records | 0 |
| over-refusal | over_refusal | fires on ≥ 50% of records | 0 |
| redundancy | redundant | hit set within 0.9 Jaccard of an existing constraint | 1 |
| undecidable | undecidable | cannot decide ≥ 10% of records | 1 |
| localisation | localised | every hit shares one value in another field | 5 |

The first four are hard rejections; the last two route to human review. That split is not politeness — the last one misfires often, as the next section shows.

## Measured: 12 candidates, 3 admitted, 4 for review, 5 rejected

| Candidate | Statement | Fires | Flags | Verdict |
|---|---|---|---|---|
| P1 | Every LEI is exactly 20 characters | 0 | vacuous | reject |
| P2 | A GB legal name must contain FUND | 95 | localised | review |
| P3 | Renewal date must not precede last update | 168 | redundant + localised | **reject** |
| P4 | Legal names must not be empty | 0 | vacuous | reject |
| P5 | Jurisdiction must equal the legal-address country | 3 | localised | review |
| P6 | Every record must carry a managing LOU | 0 (400 undecidable) | undecidable | reject |
| P7 | Cyrillic names must carry a Latin alias | 35 | localised | review |
| P8 | A GmbH name must contain a registered court | 65 | localised | review |
| P9 | Registration status must be in the published set | 0 | vacuous | reject |
| P10 | The legal form must appear in the legal name | 91 | — | **admit** |
| P11 | Every record must carry a registration number | 20 | — | **admit** |
| P12 | A record declared by the entity alone must state an alias | 16 | — | **admit** |

Human reading drops from 12 to **7** (3 admitted plus 4 for review); five are rejected mechanically.

Three rejections deserve a sentence each.

**P1 and P9 are the vacuous kind**: LEI exactly 20 characters, status in the published set — neither fires once on 400 real records, because the data already looks like that. They are not wrong rules; they are **rules that can never fail**, and chapter 2 established that a declaration which cannot fail cannot be proven.

**P3 is the redundant kind, and the most instructive**: it fires 168 times and looks valuable, but its hit set is **0.98** identical to the existing C5. It adds no information, only a second count of the same records — and the previous chapter already showed that a rule refusing 168 records (chapter 19's second antipattern) looks a great deal like a good rule.

**P6 is the undecidable kind**: the `managingLou` field does not exist in this slice at all (appendix D lists it under `fieldsDropped`), so all 400 records are undecidable. The gate has to distinguish that from "fires zero times": one means the rule has nothing to say about the data, the other that the data has nothing to say about the rule.

## What happens when a detector is written wrong

`localised` is the easiest one to turn into a noise source, and I hit two traps writing it, which is why they are in the text.

**Trap one: using a field that is constant across the dataset as evidence.** The first version noticed that P10's 91 hits all had `entityStatus` ACTIVE and called it localised. But the slice was drawn with `entity.status=ACTIVE` — **the whole dataset holds one value**, so the field distinguishes nothing.

**Trap two: using the rule's own field as evidence.** P12 says records declared by the entity alone must state an alias; naturally every hit has `corroborationLevel=ENTITY_SUPPLIED_ONLY`. That is the definition of the rule, not a bias in it.

The fix is two `continue`s:

<!-- code: cbg/builder_gate.py#localisation -->
```python
def localisation(records: list[dict], hits: set[int], own_field: str) -> tuple[str, str] | None:
    """Is this rule really about one slice of the data?

    Two guards, both learned by watching this detector misfire. A field that takes one
    value across the whole dataset cannot distinguish anything (this slice is 100%
    ACTIVE by construction), and the field the rule itself references is not evidence
    of localisation - a rule about registration numbers is allowed to look at them.
    """
    for field in FIELDS_TO_CHECK_LOCALISATION:
        if field == own_field:
            continue
        dataset_values = {r.get(field) for r in records}
        if len(dataset_values) < 2:
            continue
        hit_values = {records[i].get(field) for i in hits}
        if len(hit_values) == 1 and None not in hit_values:
            return field, str(next(iter(hit_values)))
    return None
```

After those two lines, `localised` goes from "six hits, mostly noise" to "five hits, each with a reason": P2's hits are all GENERAL category, P7's all RU, P8's all DE — these rules really are about a slice, and a human has to decide whether it is the slice they meant.

Which is why `localised` routes to review rather than rejection: **a detector's false-positive rate decides whether it may judge or only hint.** Anything that can be fooled by the distribution of the data is only allowed to hint.

## The thresholds are choices, so they are written down

Every threshold here could be different, so each one carries its reason. `vacuous` uses zero firings: a rule that never fires cannot be distinguished from clean data, and therefore cannot be proven. `rare` uses 1–2: that is the signature of constant matching — the rule is really about one specific value and dies on the next data source. `over_refusal` uses 50%: when more than half the records violate at once, the rule is usually describing a lawful state (chapter 19's renewal rule refuses 42% and is already close). `redundant` uses 0.9 Jaccard: below that, overlapping hit sets can still carry new information; above it, the rule is a paraphrase. `undecidable` uses 10%: once a field is missing at that rate, the rule's result is decided by the absence, not by the data.

All of these can change, but they have to be in the code with the reason attached. That is the book's attitude to thresholds: **a threshold may be arbitrary, but it may not be implicit.**

Ordering matters too: **run the ones that need no judgement first, because they cost nothing.** `vacuous`, `undecidable`, `redundant` and `over_refusal` are two set operations each, with no argument about taste; `localised` needs a human to read the reason, so it comes last. This round, the four hard detectors removed 5 of 12 up front, and only 7 ever reached a person — **clear the noise first, so what a human reads is what needed judging, not what anyone could have judged.**

Projects routinely get this backwards: a senior person reads 40 candidates by hand, discovers 30 are junk, and the effort is pronounced a failure. The model was not the problem; the order was.

## The model's real place in the pipeline

Back to the thesis: a model generates and ranks, it does not arbitrate. With the three stages in place the statement can be made precise.

**The model turns "writing rules" into "reading rules".** It gives you 12 candidates in minutes where a person needs half a day. It does not reduce the amount of *judgement*; it moves judgement from "think a rule up from nothing" to "assess a rule that exists". Seven candidates reach a human, not zero — that is not the pipeline being immature, it is the nature of the work.

**The stage the model is best at is the stage hardest to verify.** A model can produce 200 candidates, 190 of them vacuous; the detectors can reject those 190, but **whether one good rule appears** still depends on its understanding of the data, not on the gate. The gate guarantees bad rules do not get in. It does not guarantee good ones show up.

**The ranker is the only part that saves time, and the only part unmeasurable here.** If 200 candidates leave 10 survivors, who reads them first? The ranker decides — and its accuracy needs human labels for "which is more useful", which this repository does not have (chapter 8 explains why that labelling round could not be run).

## "Admit" does not mean "correct"

Of the three admitted, P10 is the one worth staring at: the legal form must appear in the legal name, firing 91 times, spread across CN, GB and RU, duplicating nothing, on a field that exists. It passes all six detectors.

Is it a good rule? That is a human call: the Chinese 有限公司 and the legal-form value `LIMITED LIABILITY COMPANY` will never match character by character, so on Chinese records this rule fires permanently and abundantly — and everything it fires on may be **correct data**. The gate cannot say anything about that, because it only answers "will it fail, and is anyone else already reporting this", never "is this failure really an error".

So "admit" means **"worth ten minutes of a person's time"**, not "correct". The three tiers are named admit / review / reject rather than pass / maybe / fail precisely so no reader believes the mechanical gate covers the last mile.

One direct consequence: a team that treats "admit" as "ship it" ends up with three rules, at least one of which (P10) misfires on 91 Chinese records. That is worse than having no rule at all — because it emits alerts, and alerts get switched off.

## A candidate that looks best to the model is the one to reject

There is a converse case worth stating. **Suppose you ship the model's ranking without the gate.** By its own judgement, P3 (renewal date must not precede last update) ranks near the top: clearly stated, fires 168 times, sounds like serious data governance. And P3 is exactly the candidate the gate rejects — 0.98 overlap with C5, firing on a lawful state.

The model's most confident candidate is the one most worth rejecting this round. That is not the model being stupid; its objective is different from yours. It was trained to produce *plausible* rules, not rules that make a system better. That single sentence is the reason the gate exists.

## What the six biases have in common

Read the six detectors sideways and they are versions of one question: **will this rule ever fail, where, and would anyone know?**

- vacuous and constant-in-disguise: it never fails, so it carries no information.
- over-refusal: it fails so often that failure becomes noise.
- redundant: the place it fails is already reported by someone else.
- undecidable: it does not know what it is looking at.
- localised: it fails on a slice while claiming the whole.

An admitted candidate (P11: every record must carry a registration number, firing 20 times) happens to answer all six correctly: it fails on real data, at a moderate rate, in no one else's territory, on a field that exists, spread across three countries. **"Answers all six" is a better admission test than "sounds professional", because it can be computed.**

## One sentence

**The model supplies "might be useful"; the gate supplies "actually holds"; between them sits a number that can fail.** The seven numbers in this chapter (zero firings, 1–2 records, 50%, 0.9, 10%, the hit set, the field's presence) are that sentence implemented — none needs a model, none needs a person reading an essay, all need the real data.

If a team takes one thing from this chapter, let it be the order: **make the candidates collide with the data first, then have a person read what is left.** Reverse the order and none of these numbers ever appears, because when a person reads, the data is not on the table.

## Run it yourself

```bash
python3 -m cbg.builder_gate --out runs/7-builder-gate   # 12 candidates through six detectors
```

The artefacts land in `runs/7-builder-gate/`: firings, undecidable counts, flags with reasons per candidate, and the fixture note saying these candidates were written by hand rather than by a model.

## Exercises

**One, judgement.** Your team has a model generate 200 candidate rules. Using this chapter's six detectors, which do you run first and why? (Hint: which ones can execute without a person, at the lowest cost?) If 30 survive, how do you order them?

**Two, hands-on.** Add a candidate to `CANDIDATES` that you believe is a good rule, run it, and see which of the three tiers it lands in. If it comes back `localised`, decide whether that is a true signal or the false positive this chapter describes, and say which line of the detector you would change to separate the two.
