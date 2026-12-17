<!-- status: draft -->

# Chapter 20　Exit Criteria and Transfer

> **Thesis**: Run the criteria backwards to write the triggers for abandoning the ontology, then separate what transfers to another domain from what does not.
>
> **Deliverable**: An exit checklist and a transfer checklist — six signals, their thresholds, and where the verdict flips

## Running the criteria backwards

Chapter 4 asked "should you build one". This chapter asks the same question in reverse: **what would make you stop.**

The reverse question is harder to write because it collapses into a sentiment ("stop when you no longer need it"), and a sentiment cannot be executed. The only executable form is **signal + threshold + action**, all three checkable by the next person.

So this chapter's exit checklist is entirely computed. All six signals come from artefacts this repository has already committed, and every threshold is labelled a **judgement value** — not measured, decided by a person, and any change to it earns its own ledger line (chapter 15's bookkeeping rule).

## The six signals (measured)

| Signal | Value | Threshold | Direction | Label |
|---|---|---|---|---|
| `silent_without_ontology` | **1.00** | 0.10 | fires below | judgement value |
| `violation_rate` | 0.43 | 0.60 | fires above | judgement value |
| `review_load_per_1000` | 430 | 500 | fires above | judgement value |
| `drift_per_day` | 0.0025 | 0.01 | fires above | judgement value |
| `builder_acceptance` | 0.25 | 0.10 | fires below | judgement value |
| `cost_ms_per_1000` | 2.37 ms | — | none | measured |

One at a time:

- **`silent_without_ontology` = 1.00**: with no checks at all, all 40 injected faults pass silently. If this were below 0.10, the data would already be stopping defects and the ontology would not be worth building.
- **`violation_rate` = 0.43**: 172 of 400 real records are touched. Above 0.60 the constraints are describing **the shape of the data** rather than a defect, and the scope should shrink (chapter 19's inverted-renewal rows are the candidate).
- **`review_load_per_1000` = 430**: 430 records per thousand need a person. Above 500 the bottleneck is the person, not the model.
- **`drift_per_day` = 0.0025**: 1 in 400 per day. Above 1%/day no pinned baseline survives a quarter — and what needs migrating is **the data source**, not the ontology.
- **`builder_acceptance` = 0.25**: 3 of 12 model candidates survive the gates. Below 0.10 the model stage is not producing rules worth reviewing.
- **`cost_ms_per_1000` = 2.37 ms**: no threshold, trend only. **Cost never holds a veto by itself** — it only means something alongside another signal that has already fired.

## The verdict is a distance, not a boolean

Running the declared priority gives:

```text
keep: no exit trigger is met at the declared thresholds
```

That sentence carries very little. What carries information is **how far from the edge** each signal sits, so the module sweeps every threshold and reports where the verdict flips:

| Signal | Flip point | Distance from current value |
|---|---|---|
| `violation_rate` | 0.45 | +4.7% |
| `review_load_per_1000` | 450 | +4.7% |
| `builder_acceptance` | 0.26 | +4.0% |
| `drift_per_day` | 0.003 | +20% |

Three of the four flip with a **less than 5%** tightening of the threshold — the verdict would move from "keep" to "shrink the scope" or "drop the model stage".

That is how an exit criterion should be read: **not a boolean but a distance.** "We have not hit the exit condition" means nothing on its own; "we are 4.7% away from it" is a number you can watch monthly. The first is reassurance, the second is a measurement.

## Where the thresholds come from

Honestly: from judgement. Nothing in this chapter shows 0.60 is more correct than 0.55. So the section does three things to make judgement values auditable rather than trusted.

**One, state direction and semantics.** "Fires above 0.60" and "fires below 0.10" are entirely different instructions, and getting the direction wrong is more dangerous than getting the number wrong — the first misreads "clean data" as "the system is broken".

**Two, state the flip point.** The threshold's value matters less than **which step of the sweep changes the decision**. The sweep turns that into a mechanical answer.

**Three, permit changes but require a trace.** A threshold that moved gets its own ledger line: before, after, who, why. Chapter 13's rule — a definition change gets its own line — applies here word for word.

## Three exit paths, not one

"Exit" is not a single action. On this repository's signals there are three roads:

**One, stop building.** The trigger is `silent_without_ontology < 0.10`: removing the ontology loses nothing. The cleanest road, and the rarest.

**Two, shrink the scope.** The trigger is `violation_rate > 0.60` or `review_load_per_1000 > 500`. Both point at the same thing: **the constraints are describing the shape of the data, not a defect.** The action is not deleting rules but moving them from error to warn (chapter 12's 16-cell matrix is what prices that move).

**Three, migrate the data source.** The trigger is `drift_per_day > 0.01`. This one is most often misread as "the ontology stopped working", when it is the opposite: the ontology still works and **its input is moving**. Replacing the ontology here is wasted effort — chapter 13's 0.25% per day already says the baseline will have drifted away within a quarter.

What all three share: **none of them is called "try another model".** That is not a position; it is that none of this chapter's six signals is a model metric.

## Why most teams never exit

Nobody argues against exit criteria, and yet projects never exit. Three reasons, each visible in this chapter's signals.

**One, launching has a ceremony and exiting does not.** A launch gets an announcement, a ribbon, an email; an exit gets a review nobody answers. The incentive runs one way: adding a rule wins praise, deleting one needs a justification. When `violation_rate` climbs from 0.43 to 0.61, the first instinct is "let's tune it", not "shrink the scope" — because tuning produces reportable work.

**Two, sunk cost is booked against people, not against the system.** The ledger has no line for "three months already invested", but every person remembers one. That memory silently reinterprets the `review_load` threshold of 500 as "hire another reviewer" instead of "the rules are too dense".

**Three, exit criteria are usually written afterwards.** A criterion written after the fact is necessarily loose, because its author already knows the current value — **which is why exit criteria belong next to chapter 4's six tests, on the same page, before the numbers exist.** Written then, the threshold cannot be reverse-engineered from the present.

The third deserves the most suspicion, because it describes a cognitive bias rather than a process failure: **the 0.60 you write today is probably 0.43 plus forty percent.** Every threshold in this chapter is labelled a judgement value precisely so that shows: it does not pretend to have grown out of the data.

## Three depths of transfer

In this book "transfer" is not one action but three, at rising cost:

| Depth | What changes | What carries | Example here |
|---|---|---|---|
| new fields | same domain, fields added or removed | decision skeleton, ledger, templates all stay | swapping C5 for C6 (chapter 13) |
| new domain | the subject moves from companies to machines or patients | method layer stays, schema and sampling are rewritten | 5.7% of the lines mention the domain and all of them change |
| new question type | from "is this legal" to "rank these" | only the ledger and the table checks survive | needs a chapter 16-style ablation redone |

The first is engineering, the second is porting, the third is starting over. **Conflating them produces the sentence "our ontology would work in any domain"** — true at the first depth, false at the third.

An operational test before migrating: ask whether **the word "violation" still means anything** in the new domain. If it does not — ranking, for instance — what you need is not a migration but an abandonment, and one of chapter 4's three disqualifiers is exactly "nobody reads the flags and nobody backstops them".

## Monthly review: three lines are enough

The ledger has thirteen lines; an exit review needs three.

1. **`review_load_per_1000`** — is the person the bottleneck;
2. **`violation_rate`** — have the constraints started describing the data;
3. **`drift_per_day`** — does the baseline still hold.

They map onto three of the exit paths, and the fourth (stop building) will not fire six months after launch: if you built it, shipped it and somebody reads it, `silent_without_ontology` is necessarily near 1.00. **"Stop building" is a pre-commitment question, not an operations question** — which is why chapter 4's six tests deserve a careful answer before the money is spent.

The last step of the review is not reading the numbers but **copying the three into the minutes**. That act has two side effects: it makes "how far from exit" a fact other people hold, and it makes the next threshold change require an explanation.

## Exit is not deletion

A common misreading: exit means deleting the ontology. Three things should outlive the exit, and all three are nearly free.

**One, the constraint declarations themselves.** Even when they no longer block data, the schema is the manual for the historical verdicts. Delete it and a year later nobody can explain why a record was refused.

**Two, the verdicts and the batch identifiers.** Chapter 13's three identifiers (ontology version, data batch, verdict batch) become more valuable after exit, because the question changes from "should this be refused" to "why was it refused then".

**Three, the ledger.** Thirteen lines are the input to the next build decision. The hardest cell of chapter 4's six tests — "how will you prove it works" — is usually answered by the previous ledger.

Put differently: **what exits is further investment, not the existing record.** Separating those two makes exit less frightening — and a frightening word never actually gets executed.

## The symmetry with chapter 4

Side by side, the two chapters are two faces of one page:

| Chapter 4 (before) | Chapter 20 (after) |
|---|---|
| Are there concrete failure samples? | Is `silent_without_ontology` still near 1.00? |
| Do the constraints catch enough? | Is `violation_rate` still under 0.60? |
| Does anyone read the flags? | Is `review_load_per_1000` still under 500? |
| Is the source stable? | Is `drift_per_day` still under 1%? |

Four rows, one-to-one, differing only in tense: prediction on the left, observation on the right. **Asking the same criteria in both tenses** is the book's argument in miniature — an ontology is only proven in an evaluation, and an evaluation is not one event but two: once before building, and then continuously.

## A counter-example: turning the ontology into a platform

One failure shape these signals catch early: **an ontology project becoming a platform project.**

The start is usually reasonable: "since these constraints are useful for judging this company, let us expose them as a service other teams can call." The scope grows from "a check inside one flow" to "the company's rules platform", and every step looks like a natural extension.

Measured against this chapter's signals, three things happen:

- **`violation_rate` rises**, because other teams' data looks different and the same constraint fires more often on it;
- **`review_load_per_1000` rises**, because every false positive generates a complaint to answer;
- **`drift_per_day` rises**, because there are now five sources and any one of them moving counts as drift.

Three signals head for their triggers at once, and the usual response is to hire. This is what chapter 4's three disqualifiers exist to block — not the technology, the scope creep.

An operational brake: **before handing the constraints to a second team, require them to run `exit_criteria` and fill in the six signals.** If their `violation_rate` is above 0.60, they are not a team that should adopt your platform — your constraints do not hold on their data. Those two situations call for entirely different responses.

## The verdict code

<!-- code: cbg/exit_criteria.py#verdict -->
```python
def verdict(values: dict, thresholds: dict) -> list[str]:
    """Declared priority: stop > migrate source > shrink > keep. First match wins."""
    fired = []
    def fires(name: str) -> bool:
        spec = SIGNALS[name]
        t = thresholds.get(name, spec["threshold"])
        if t is None:
            return False
        v = values[name]
        return v < t if spec["direction"] == "below_fires" else v > t

    for name, action in (
        ("silent_without_ontology", "stop: the ontology does not pay for itself"),
        ("drift_per_day", "migrate the data source before touching the ontology"),
        ("violation_rate", "shrink the scope: the constraint describes the data"),
        ("review_load_per_1000", "shrink the scope: the review queue is the bottleneck"),
        ("builder_acceptance", "drop the model stage: keep the mechanical gates"),
    ):
        if fires(name):
            fired.append(f"{name} -> {action}")
    return fired
```

Two design choices worth naming.

**The priority lives in the code rather than being a flat list of triggers.** "Migrate the data source" precedes "shrink the scope" because shrinking the scope leaves the source problem intact. The order is itself a judgement, so it belongs in code rather than in somebody's memory.

**With nothing fired it returns a conditional sentence** (`keep: no exit trigger is met at the declared thresholds`) rather than an empty list. An empty list reads as "the check did not run", while a full sentence can be pasted into the minutes.

## Transfer: what comes with you

The most over-claimed sentence in this territory is "the method is general". The chapter turns it into a count: `cbg/` is 5,021 lines, of which **288 (5.7%) name a domain field directly** (LEI, OFAC, jurisdiction, renewal date…). The count is taken over every module in `cbg/`, so it moves as the code grows — read it from `runs/20-exit`, do not copy it.

| Kind | Modules | Travels? |
|---|---|---|
| decision skeleton | `validate.py`, `degradation.py` | **yes**: the level × policy matrix is domain-free |
| ledger and templates | `ledger.py`, `evallint.py`, `templates/` | **yes**: three labels, four table checks, both general |
| comparison methods | `graph_query.py`, `expressions.py` | **yes**: four questions three ways, five expressions, all field-independent |
| drift and migration | the shape of `drift.py` | **yes**: two-batch diff plus the incremental-vs-full acceptance test |
| concrete constraints | `schema.py`, `lei.py` | **no**: C1's check digits and C5's field combination are domain facts |
| sampling and figures | `fetch-case.py`, 172, 0.43 | **no**: the 4×100 sample and this batch's exact counts |

In one line: **what travels is how you prove it; what does not is what gets proven.** This book's method layer is the former and its case layer the latter — sold together as one thing, they become the genre this book is arguing against.

And three things inside "how you prove it" must never be dropped: **the two denominators are never merged**, **every number carries its definition and label**, **every rule has a retraction condition**. None of the three depends on the domain; healthcare, finance and industrial inspection all need them equally.

## Run it yourself

```bash
python3 -m cbg.exit_criteria --out runs/20-exit   # six signals, the verdict, and where each threshold flips
```

Artefacts in `runs/20-exit/`: `metrics.json` and `report.md` (six signals, the verdict, four flip points, and a transfer verdict for 28 modules).

Porting it to your project, the only thing to change is where each signal's value comes from and its threshold — **the actions and the priority order stay**.

## Exercises

**One, judgement.** Three months later `review_load_per_1000` has gone from 430 to 520 with the other five signals unchanged. What does the action table say to do? If `violation_rate` also climbs from 0.43 to 0.51, does the action change, and why?

**Two, hands-on.** Move "shrink the scope" ahead of "migrate the data source" in `verdict`'s priority, rerun, and record how the verdict and the flip points change. Then answer: can the priority be reordered freely? If not, in which file should the answer to "who decides the order" live?
