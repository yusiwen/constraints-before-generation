<!-- status: draft -->

# Chapter 5　What an Ontology Costs

> **Thesis**: Bootstrapping costs expert hours rather than annotation hours; steady-state cost sits in ownership and change process. Three lightweight substitutes are given, each with its ceiling.
>
> **Deliverable**: A cost table split in two halves — the measurable half with numbers, the unmeasurable half with reasons — and the measured ceiling of each substitute

## Two kinds of money, never in one table

Any meeting about ontology cost falls apart within a minute: one side says "it is only a few rules", the other says "you have no idea how expensive this is to maintain". Both are right, and they are talking about two different kinds of money.

One kind can be measured: milliseconds per pass, lines of code, bytes of storage, how many files a constraint change touches. That half has numbers in this chapter, and you can recompute them on your own machine.

The other kind cannot: expert hours to write the declarations, meetings per change, who signs when it breaks. There is no data for that half in this repository — no time log, no ticket history, no minutes. **Writing that half as numbers is the most common way a book like this lies.**

So the table below is split, and every cell says which half it belongs to. That is not caution; it is the minimum standard for a cost discussion: **a table mixing measurement with rumour is more dangerous than no table**, because it looks evidenced. You will see "0.926 ms" and "one to two person-weeks" side by side — the first you can recompute, the second can only be discussed as an estimate, and mixing them silently costs three orders of magnitude of credibility.

## The measurable half: the ontology is cheap, what surrounds it is not

| Item | Value |
|---|---|
| Lines in the five constraint functions | 46 |
| Lines in the repository's code (`cbg/`) | 2,511 |
| Share taken by declarations | **1.8%** |
| Share taken by evaluation code | **60.7%** |
| One pass over 400 real records | 0.926 ms (2.31 µs/record) |
| Extrapolated to 100k records | 231 ms |
| Ontology bytes : data bytes | **1 : 958** (6,176 B : 5,918,997 B) |

Those four numbers say one thing: **the declarations are the cheapest part of this.** Forty-six lines, 1.8% of the code; 0.93 seconds for 400,000 records; a 6 KB model file against data three orders of magnitude larger.

The evaluation code around it takes 60.7% — experiments, ablation, entity resolution, the degradation matrix, attribution, antipattern reproductions, the extraction pipeline, leave-one-out. That ratio is not a quirk of this book; it is the price tag on "an ontology can only be proven by evaluation": **the 46 lines you buy need thirty times their size in code to prove they are worth anything.**

Pay only the first half and you get "a handsome schema" plus a report nobody can contradict. That is why chapter 4's card asks whether a test exists that could fail — without evaluation code, those 46 lines never fail, and therefore never get proven.

## Change surface: changing a constraint is not changing those 15 lines

| Constraint | Function body | Files referencing it | Total mentions | Mentions/definition |
|---|---|---|---|---|
| C1 type | 6 | 9 | 20 | 3.3× |
| C2 cardinality | 6 | 8 | 21 | 3.5× |
| C3 range | 12 | 9 | 23 | 1.9× |
| C4 temporal | 7 | 6 | 15 | 2.1× |
| C5 cross-field | 15 | 10 | **41** | 2.7× |

C5 is defined once and referenced 41 times across ten files — the prose discusses it, the evaluation code uses it, the bad samples assert on it, the report template lists it. That is not redundancy, it is the constraint being alive in the system; but it also means **changing C5 costs the 41 references, not the 15 lines.**

The most useful ratio is C2's 3.5×: a six-line cardinality check moving 21 places. C3 sits at 1.9× because it is written long (12 lines) and used in a few spots.

Why use reference surface rather than line count to price maintenance? Line count measures the cost of writing; reference surface measures the cost of understanding. A six-line rule in one place takes a newcomer two minutes; the same rule across nine files and 21 mentions takes him half a day to be sure "changing this will not break that". The bulk of maintenance is never typing, it is confirming.

Use it as a budgeting tool: **before adding a constraint, estimate its reference surface.** A constraint referenced only by the schema itself is probably one that will never fail; one referenced from ten files is the kind that deserves a review.

## Bootstrapping buys expert hours, not annotation hours

This is the chapter's one claim that cannot be proven with numbers here, but the mechanism explains why annotation cannot replace it.

**What annotation can answer:** "are these two records one entity", "is this value a violation". Give a labeller a codebook and 60 pairs and the labels are trustworthy — that was chapter 8's original plan.

**What annotation cannot answer:** "should this constraint be an error or a warning", "does this rule belong in the database or the model", "when this field is missing 40% of the time, do we refuse or flag". Those answers are not in the data; they are in "who bears what when it goes wrong" — architecture decisions, not labels.

So the bootstrapping cost is: one or two people translating "what does not count" into sentences a machine can decide, and deciding the disposition for each. Three of this book's five constraints are errors and two are warnings, and that split was not read off the data; chapter 12's 16-cell matrix computes its consequences only afterwards (C5 as an error refuses 43%).

**Why the cheaper thing is the less useful thing:** annotation buys "what the data looks like", while a prototype needs "what the rules should be". The first parallelises and outsources; the second can only happen with whoever holds the decision. Two different kinds of hours, not convertible.

## Steady-state cost sits in ownership and change process

A year after launch the problems are rarely "the constraint is wrong". They are these four.

1. **Nobody owns it.** The rule lives on someone's branch; when he leaves nobody dares change it. The test is crude and effective: who made the last commit on this constraint, and are they still here. `git log` answers per constraint.
2. **Changes have no exit.** Requirements move, rules do not, so downstream teams patch around them — chapter 19's fifth antipattern.
3. **Severity drift.** Someone flips an error to a warning to unblock a release, and three months later nobody remembers why.
4. **Rotting references.** The docs still say C5 is an error while the code says warning. This book gates two variants of that (`check-pasted-code.py`, `check-licences.py`); in most teams this one is caught by a human reading.

Three of the four are process problems, not technical ones. That is what "steady state sits in ownership and change process" means: **it spends human attention, and attention costs five orders of magnitude more than CPU.**

The third deserves an example, because it is the most invisible. C4 (temporal order) is a warning here, and chapter 12 gives the reason: it fires zero times on 400 real records, so as an error it would change nothing — but the day upstream data starts inverting dates, a warning alerts and an error blocks. Both choices are equivalent before that day and very different after it, so the decision **happens with no evidence at all.** Three months later the only witness is `git blame`; if that commit message says "fix", the decision is lost forever.

This book forces the trace: every constraint's `severity` carries a comment in `schema.py` saying why, and chapter 12's matrix turns the four choices into numbers. That is the whole of what can be done — it does not prevent drift, it makes drift leave a mark.

## Three lightweight substitutes, each with a ceiling

When a team declines to pay the above, there are three usual choices. All three are real, and all three have a specific ceiling — the numbers below were run, not estimated.

| Substitute | Can express | Catches of 40 injected faults | Flags on 400 real records | Loses which kinds |
|---|---|---|---|---|
| Database constraints only | C2, C3 | **16** | 0 | type, temporal, cross-field |
| JSON Schema only | C2, C3 | **16** | 0 | type, temporal, cross-field |
| Human review of a 5% sample | whatever an eye catches | — | finds 10/172 (**5.8%**) | everything outside the sample |

Read the three rows separately.

**Database constraints** do more than most people assume: not-null, unique, foreign keys, enums, two columns in one row. What they cannot do is anything needing computation (C1's ISO 17442 check digits), anything across records (identity), and anything needing version semantics. 16 of 40, three kinds lost.

**JSON Schema** hits the same structural ceiling: shapes and enums are its strength, cross-field and temporal are its blank. It differs from database constraints in where it runs, not in what it can say — hence the same 16 of 40.

**Sampled human review** is the easiest to sell to a manager and the only one that can be punctured with a number: reviewing one record in 20 (5%) finds **10 of the 172** records carrying a violation, 5.8%. The problem is not that people read badly; it is **coverage** — violations are not uniform in the data, they cluster by jurisdiction and by upstream feed.

There is a fourth option, not in the table but very common: **build nothing, rely on process** — a signature before every load, an audit trail after every incident. Its ceiling is the hardest of all and follows from the numbers: whoever signs has to see every record, because sampling covers 5.8%. Process cost therefore grows linearly with data volume, while the other three stay constant. Ten times the data, ten times the signing; the 46 lines barely move.

Put together, the substitutes save you those 46 declarations and the thirtyfold evaluation around them, and the price is that you do not know about 24 of 40 faults and 162 of 172 flagged records. **Before an incident that cost is zero; after one it is everything.**

## A counter-intuitive corollary: the more constraints, the cheaper each one

Reading this chapter's tables sideways yields a corollary that does not match intuition. The fixed cost — data plumbing, evaluation apparatus, report template — is paid once. What you built for the first constraint is almost entirely reused by the second. From there, the marginal cost of a constraint is "write it plus estimate its reference surface", while the information it adds — the class of fault it can catch — does not shrink with each new rule.

The corollary has a dark side worth naming: cheap marginals invite teams to add rules without choosing. And rules nobody deletes only grow their reference surface. The reason this repository has five constraints is not that more could not be written — a real system can hold fifty — but that each addition needs someone to answer "who handles it when it fails". A rule that cannot get that answer turns 46 lines into 60 and turns the possibility of failure into noise.

## Should you pay

Joining chapter 4's card to this chapter's table gives an order:

1. Is there a statement that can be violated? (No → you need a document, not an ontology.)
2. What does one failure cost? (Nothing → do not build it.)
3. Will you write thirty times its size in evaluation code? (No → you will get 46 lines that never fail.)
4. Who owns it, and what process changes it? (Cannot say → it will be routed around within a year.)

The third is the one most often skipped, and it is exactly where this chapter's 60.7% comes from.

## The measurement method has to be reproducible too

Where the milliseconds come from has to be reproducible, or the whole table is hearsay. This is the chapter's only measurement code: best of 20 passes (the question is what the check costs, not what the machine was doing), measured at 100, 200 and 400 records to confirm the cost scales linearly with record count — linear is what makes extrapolation legitimate.

<!-- code: cbg/cost.py#runtime -->
```python
def runtime(records: list[dict]) -> dict:
    def best(subset: list[dict], repeats: int = 20) -> float:
        fastest = float("inf")
        for _ in range(repeats):
            t0 = time.perf_counter()
            for r in subset:
                schema.check(r)
            fastest = min(fastest, time.perf_counter() - t0)
        return fastest

    full = best(records)
    out = {"ms_total_400": round(full * 1000, 3), "us_per_record": round(full / len(records) * 1e6, 2)}
    # Scaling: the same check over 1/4, 1/2 and the whole set. Linear means the cost
    # is per record, not per batch, which is what makes the numbers extrapolatable.
    for n in (100, 200, 400):
        ms = round(best(records[:n]) * 1000, 3)
        out[f"ms_at_{n}"] = ms
    out["projected_ms_per_100k"] = round(out["us_per_record"] * 100_000 / 1000, 1)
    return out
```

The `projected_ms_per_100k` line is an extrapolation, not a measurement — the 231 ms in this chapter is extrapolated too. In a report it must be labelled "linear extrapolation at about 2.3 µs per record", never "measured: 231 ms for 100k". That is this book's standing rule for time numbers: **measurement and projection are written apart, even when they agree.**

## Run it yourself

```bash
python3 -m cbg.cost --out runs/5-cost      # the cost table, the substitutes, the reference surface
```

The artefacts land in `runs/5-cost/`: the raw data behind this chapter's two tables, plus the three "declared not measured" items — which are not laziness, they are how this book handles not knowing.

## Exercises

**One, judgement.** Your team already has database constraints (not-null, unique, enums, two-column comparisons) and a JSON Schema check upstream. Using this chapter's numbers, what fraction of the 40 faults are you already covering? Which classes remain? If the remaining classes cause two incidents a year at cost X each, how would you write that page for your manager?

**Two, hands-on.** Change `DB_EXPRESSIBLE` in `cbg/cost.py` to `("C1", "C2", "C3")` — pretending a database can run a checksum — and rerun. Watch the three numbers on the `db_only` row. Then explain, using chapter 3's reasoning, why C1 cannot actually live in a database constraint, and why this pretence makes the substitute look far better than it is.
