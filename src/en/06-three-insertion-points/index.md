<!-- status: draft -->

# Chapter 6　Three Insertion Points

> **Thesis**: Prompt constraints, constrained decoding, and post-validation each block some failures and leak others. Why at least two layers must be present at once.
>
> **Deliverable**: Three minimal implementations and the list of samples each one leaks when used alone — including one hole that no validator can see

## Three positions, not three options

"Add the constraint" has at least three landing points, and they are not three spellings of one thing:

- **In the prompt**: ask the model not to emit violating values.
- **In decoding**: exclude tokens that cannot form a legal value (constrained decoding, grammars, structured output).
- **After the fact**: the value exists, now check it.

These get treated as one ladder where earlier is better. This chapter shows they see **different things**, so they are not a ladder but three positions — and the position decides what you can **never** see.

## Measured: 0 / 24 / 40

The same data — 400 real records plus 40 single-fault injections — through each mechanism:

| Insertion point | Mechanism | Catches of 40 | Flags on real data | Leaks which kinds | Measurable |
|---|---|---|---|---|---|
| prompt constraint | an instruction, no enforcement | **0** | 0 | all five | no (see below) |
| constrained decoding | shape and closed sets | **24** | **0** | cross-field, temporal | yes |
| post-validation | the five constraints | **40** | **172** | — | yes |

Before the three numbers, look at one constraint (C5: an entity cannot be ACTIVE while its registration is LAPSED) written at all three positions:

- **In the prompt**: one sentence, "do not emit records where the entity is ACTIVE and the registration LAPSED". Readable, editable, free — and a suggestion.
- **In decoding**: not expressible. Constrained decoding constrains token by token; when the first field is emitted the second does not exist yet, so no grammar can say "these two fields may not take this pair of values".
- **In validation**: 15 lines (quoted in full in chapter 3), two directions, warning severity, 0.117 ms over 400 records.

The same sentence costs "a natural-language sentence", "cannot be written" and "15 lines" at the three positions, while the strength of the guarantee goes from zero to zero to certain. That asymmetry is the skeleton of this chapter.

## Why the prompt row is 0 and not "some percentage"

Putting a real leak rate on a prompt requires a model call. There is no model client in this repository, so the number cannot be filled in — **filling it would be inventing it**.

But 0 is not invented; it has a precise meaning: **a prompt is not an enforcement mechanism in any sense.** It changes a distribution, not a legality test. You can push a violation rate from 10% to 1%; you cannot make it zero, and you cannot get an observable record when it fails. Chapter 16's three fake comparisons include exactly this: rewriting the prompt catches none of the 40 structural faults.

So the correct reading of that row is not "prompts are useless" but **"prompts are not measured in this column"**: they reduce frequency, they do not guarantee. A prompt-only system fails "occasionally, and nobody knows", which is the shape of all three collapse points in chapter 1.

## Constrained decoding: 24 of 40, and silent on real data

Constrained decoding does more than many assume and less than many assume. Its boundary is mechanical: **it can only see the shape of a string and membership in a set.** It cannot compute, cannot relate two records, cannot order two dates.

<!-- code: cbg/insertion.py#decoding_violations -->
```python
def decoding_violations(record: dict) -> list[str]:
    """Shape-level enforcement only. Deliberately generous to the layer: anything a
    grammar could plausibly check is included, so the leak reported below is a floor,
    not a ceiling, on what constrained decoding misses."""
    out = []
    if not LEI_SHAPE.match(str(record.get("lei") or "")):
        out.append("lei:shape")
    if not str(record.get("legalName") or "").strip():
        out.append("legalName:empty")
    if record.get("entityStatus") not in schema.ENTITY_STATUS:
        out.append("entityStatus:set")
    if record.get("registrationStatus") not in schema.REGISTRATION_STATUS:
        out.append("registrationStatus:set")
    for f in ("legalAddress", "headquartersAddress"):
        country = (record.get(f) or {}).get("country")
        if country is not None and country not in schema.ISO3166:
            out.append(f"{f}.country:set")
    for f in ("initialRegistrationDate", "lastUpdateDate", "nextRenewalDate"):
        v = record.get(f)
        if v is not None and not DATE_SHAPE.match(str(v)):
            out.append(f"{f}:shape")
    return out
```

That function is **deliberately generous**: everything a grammar could plausibly check is in, including date shapes. So 24 is a **lower bound** on the leak — a real constrained decoder typically does not even carry the full ISO 3166 set.

Why can decoding not do cross-field, in principle? Because generation is autoregressive: when token 13 is emitted, token 200 does not exist. A grammar can enforce a local constraint like "a digit may appear here" with certainty, but it cannot make a promise about a value it has not produced. Some implementations work around this with plan-then-fill or parse-and-retry, at the price of a full regeneration per retry — chapter 15's latency account prices that.

The 24 caught are shape and set faults. The two leaked are **cross-field** and **temporal**, both of which require seeing two values and understanding their relation.

The third column matters more: **decoding flags zero records on 400 real records.** Not because it is useless, but because real data is well-formed — no registry emits a 19-character LEI. Shape checking pays off on the day an upstream feed changes format, and is necessarily silent otherwise. Chapter 3 computed the same phenomenon: level R1 fires zero times on real data and catches 24 injected faults.

## Post-validation: 40 of 40, but only over what arrives

The third row is the five constraints this book has been using: all 40 faults, 172 real records flagged.

On that column, post-validation is the only complete layer. But "complete" has a precondition nobody writes down: **it can only validate values that arrived.**

## The second layer is a counter, not a second validator

Plug in chapter 11's lossy format: 400 records rendered as bare-comma CSV and parsed back, and **9 do not arrive** (a comma in the legal name shifts the columns).

Now watch post-validation:

| | Records | Post-validation flags |
|---|---|---|
| Arrived intact | 400 | 172 |
| After losing 9 | 391 | **166** |

The flag count falls from 172 to 166 and **not one check fails.** Six of those 9 lost records carried a violation — they disappeared along with their violations, and the validator never had a chance to see them or any reason to alert.

This is the chapter's most important sentence: **a validator only sees what arrives, so one layer has to watch arrival itself.** That layer needs no domain knowledge, only two numbers: how many came in, how many went out. The difference between 9 and 0 is the difference between "a batch quietly vanished" and "somebody got woken up".

So "at least two layers" does not mean "write more rules"; it means **two different kinds of check**: one judging whether a value is right, one judging whether the value is still there. Each is blind to the other's failure.

## Why "we did all three and still failed"

Consider the common version of that complaint. Three answers.

**First, the three layers may all be watching the same failure.** If decoding and post-validation enforce the same rules (shape and sets), together they are one layer. Chapter 2's 5×5 identity matrix showed the constraints do not overlap; it did not promise the *checks* do not. Duplicated checks create the impression of depth with none of the substance.

**Second, all three assume the input is complete.** That is the entire reason a counter exists.

**Third, the failure signals differ in volume.** Decoding failure refuses generation (loud). Validation failure writes a violation record (fairly loud). Counting failure usually has no alert configured (silent). A system's reliability is set by its weakest link, and the weakest link is the one most likely to be unwatched.

There is a fourth reason the three-layer story fails in practice, and it is organisational rather than technical: the three layers usually belong to three different people. Decoding lives with whoever owns the model call, validation with whoever owns the pipeline, counting with whoever owns the scheduler — if anyone. Each is measured against their own layer's health, and nobody is measured against the gap between them. The gap is where the 9 records go.

## The working arrangement

| Layer | Responsible for | Never sees | Cost |
|---|---|---|---|
| decoding | shape, sets, types | cross-field, temporal, cross-record | one table lookup per token |
| post-validation | the five semantic constraints | records that never arrived | 2.31 µs per record |
| counter | arrival volume, batch consistency | whether values are right | two integer comparisons |

Order matters: decode early, validate in the middle, count at the door. Counting has to sit earliest because it is the only layer that can see something is missing; placed last, it is blind to whatever was lost upstream.

The counter should not watch a single total either. Three numbers together mean something: **arrivals this batch, the arrival-rate change against the last batch, and whether the batch fingerprint matches.** With only the first you cannot distinguish "upstream sent less" from "we dropped it"; the second gives you a trend; the third (appendix D's sha256) tells you whether this is even the same batch.

A typical incident: upstream renames a column from `legal_name` to `legalName`, the parser stops matching, and the whole column becomes empty — but the record count is unchanged, so the counter stays quiet too. That class needs a fourth count, the non-empty rate per field, and in this book's constraint set that is exactly C2 (exactly one non-empty legal name). So C2's value is not what it catches but that **it is the only constraint that can speak at the counting layer**.

## A common mistake: treating the prompt as the first layer

Putting the prompt ahead of decoding and calling it "the first line of defence" is the most common design error in this class of system. The problem is not its effect but that **it makes the two layers below meaningless**: once a team believes "the model already knows not to emit bad values", decoding and validation get dropped as redundant, or get added with nobody watching the alarms. Counter-example four in chapter 19 is exactly this shape — infrastructure silently collapsed 91 names to the empty string while the report said everything was normal.

The right placement is to treat the prompt as **a way to reduce noise**, not as a layer of defence. It is worth writing; it does not go in the three-layer table, because it has no failure signal.

## If you can afford only two

Resources are never sufficient. According to this chapter's numbers, the priority order is:

**The first layer is always the counter.** It costs approximately nothing (two integer comparisons) and covers a failure — missing data — that nothing else covers. A system with only a counter is crude, but it shouts when half the data disappears.

**The second is post-validation.** It covers the entire "wrong value" class, and the part decoding can cover (shape errors) is a subset of it. Post-validation contains decoding's ability; the reverse is false.

**Decoding is an optimisation, not a defence.** Its real value is cost: stopping malformed output at generation time saves downstream processing and retries. That is a performance argument, not a reliability one.

That ordering has a testable consequence worth stating: remove the counter, and every remaining check still passes while the data quietly shrinks. Remove post-validation instead and the counter still reports 400 in, 400 out, while the values inside are wrong. Both removals are silent in their own way; only the second one is easy to detect after the fact, because a wrong value can be compared against a source, whereas a missing record leaves no trace to compare. Missing data is the hardest failure to argue about in a postmortem, which is precisely why it deserves a layer of its own.

Strip the layers in that order and you are left with "knows something is missing, not what is wrong". Strip them in the opposite order and you are left with "shape always right, content possibly half missing, nobody knows". The first is fixable; the second is not.

One more thing about the costs in that table, because they are not comparable units. The decoding figure is paid per generated token and cannot be computed without a model; the validation figure is 2.31 microseconds per stored record and is measured; the counting figure is two integer comparisons per batch and is effectively free. Presenting them side by side in milliseconds hides the fact that the cheapest layer is the only one whose absence is invisible. Cost tables in this domain should carry a column for "how would we notice this layer failing" — and for the counter the answer is "we would not, until something else breaks".

## One sentence

**Position decides sight, and sight decides what you can never see.** A prompt has no enforcement (write it anyway — it reduces noise); decoding only sees shape and sets and only speaks when shape breaks; validation sees all five kinds but only over what arrived; a counter understands nothing and is the only layer that notices 9 missing records. None replaces another, because their failures do not overlap.

## Run it yourself

```bash
python3 -m cbg.insertion --out runs/6-insertion   # three layers, plus the lossy-extraction arm
```

The artefacts land in `runs/6-insertion/`. The two rows near the end (172 → 166) are the chapter's core number: the problem is not that the validator is weak, it is that the validator cannot see outside the door.

## Exercises

**One, judgement.** Your system fully validates before storing, and validates the answer again after retrieval, with both validators using the same rules. Using this chapter's framework, which layer is missing? If extraction silently drops 3% of records, what does each validator say?

**Two, hands-on.** Change `LEI_SHAPE` in `cbg/insertion.py` to require only a length of 20 (`^.{20}$`) and rerun. How does the decoding row's caught count move from 24? Which kind now joins the leaked list? If a team shipped that loose grammar, when would they discover it is not enough?
