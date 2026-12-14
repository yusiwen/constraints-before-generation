<!-- status: draft -->

# Chapter 12　Constraints and Validation

> **Thesis**: How to land five constraint kinds — type, cardinality, range, temporal, cross-field — and what each degradation strategy (drop, mark uncertain, refuse) costs.
>
> **Deliverable**: Four equivalent expressions of one constraint plus a degradation-strategy selection table

## What this chapter is about

Constraints are the easiest part of the system to write: a constraint is a function from a record to zero or more violations. What is hard is what happens **after** it fires.

That step is hard because four possible actions produce four different products, while differing in code by one string:

- **accept** — admit it as if nothing happened. The violation becomes a line in an audit log nobody reads.
- **mark_uncertain** — admit it flagged. Recall is preserved; the price is that every consumer must honour the flag.
- **drop** — remove it silently. The row stops existing, and nobody is told.
- **refuse** — reject it, and keep the refusal itself as a record. The query surface stays clean.

One violation, four products. This chapter settles how the five kinds land, how to write one constraint four ways, and what each strategy costs.

## Five constraints, one per kind

The data is the same 400 registry records used throughout this part.

| kind | what our constraint does | times it fires on real data |
|---|---|---|
| type | the LEI must satisfy ISO 17442 shape and check digits | 0 |
| cardinality | exactly one legal name per record; aliases are a different relation | 0 |
| range | statuses and countries come from closed sets (enums + ISO 3166-1) | 0 |
| temporal | the last update must not precede the initial registration | 0 |
| cross-field | entity status and registration status must not contradict | **172** |

The first four are zero, and that column needs an explanation or a reader will conclude four constraints are useless.

**Zero here means the source has already excluded that class of error.** GLEIF LEIs are checksum-verified at issue, legal names are mandatory, statuses are enums, and dates are ordered when signed. Those errors do not fail to exist; they do not occur **in this source**. So a constraint's value cannot be measured by how many rows it catches; it must be measured by **who could break it**. Point the same constraints at a source you scraped, joined and hand-entered, and the first four kinds become the main front.

This is also what chapter 1's bad sample was saying: five constraints covering five fault kinds is a consequence of the design. **A layer that never fires on real data can still be necessary; a layer that fires 172 times on real data can still add nothing** — C5's 172 are fully contained in the source's own `conformityFlag` (182 ⊃ 172). Being able to say both is what it means to have actually read the data.

## Severity is a criterion, not a preference

Each constraint also carries a level: error or warn. The level decides which degradation paths are available — an error may refuse, a warn may only flag. Get the level wrong and every downstream decision is wrong with it.

The criterion is one sentence: **could this value be legal?**

- A failed checksum: no legal reading. error.
- An empty required field: no legal reading. error.
- A value outside the enum: no legal reading. error.
- A last update before the initial registration: could be a backfill, a migration, a rewrite after a merger. warn.
- Entity ACTIVE with a lapsed registration: could simply be an unrenewed registration — 172 of the 400 records carry that combination, and in 168 of them the renewal deadline really does precede the last update. warn.

Chapter 16's ablation gives the measured consequence of that split: 24 error-level faults refused, 16 warn-level faults flagged. That is not a configuration outcome; it follows directly from the level definitions.

## Three ways a constraint goes wrong

Three of this round's five constraints misbehaved, all for real, and the cases are more useful than the principles.

**Written wrong: treating an LEI as an IBAN.** The first C1 used IBAN's mod-97 rotation. LEIs use ISO 17442's mod 97-10; the two look alike, but the shift and the weights differ. Result: all 400 records rejected — and "everything rejected" is indistinguishable on a dashboard from "the data is entirely broken", so it took a full round to establish that the checksum code, not the data, was at fault. **A wrong validation layer is more dangerous than none**: it rejects everything, and it rejects with confidence.

**Written too wide: C5 fired 172 times and added nothing.** The source's own `conformityFlag` marks 182 records non-conforming and fully covers C5's 172. The constraint was not wrong, it was redundant. The test is not the firing count but the **intersection between what it catches and what is already known**: if the intersection is itself, you have recomputed somebody else's conclusion.

**Written too strictly: treating 168 facts as errors.** Add "the renewal deadline must follow the last update" to C4 and you reject 168 legal records. The rule looks entirely reasonable and happens to be backwards — those 168 mean "expired and not renewed".

The lessons point in different directions: wrong causes system-wide false refusals, wide creates false confidence, strict damages legal data. All three are stealthier than having no constraint, because all three produce a number that looks considered.

## Constraints never repair

One discipline deserves its own section: **a constraint judges; it does not repair.**

Repair is tempting because it makes the violation count fall immediately. The three usual repairs each have a price:

- **Change the value**: map `ZZ` onto the "closest" country. The record is now fabricated, and nobody knows it used to say `ZZ`.
- **Supply a default**: fill an empty legal name with `UNKNOWN`. Empty names and companies actually called UNKNOWN are now permanently merged, and nothing downstream can separate them again.
- **Truncate**: cut an over-long name to the column width. You get a name no entity has, and it looks perfectly legal.

All three make the violation rate prettier while converting a repairable error into an unrepairable one. The correct move is to pass the violation on unchanged, let policy decide its fate (refuse, flag, drop, accept), and keep the provenance.

The first paragraph of `cbg/schema.py` states the rule: constraints never mutate, never repair, never guess; repair is a policy decision and lives in `validate.py`. Separating them has a side benefit: the same records can be replayed under different policies, which is the only reason the two tables below exist. If constraints repaired as they went, you could never measure which is more expensive, repair or refusal.

## Four expressions of one constraint

A constraint can live in four places, with different powers and costs:

| expression | typical form | expresses | cannot express |
|---|---|---|---|
| OWL axioms | `disjointWith`, `FunctionalProperty` | logical relations between classes and properties, reasoner-checkable | cross-record, cross-source, real-time tests |
| SHACL shapes | `sh:datatype`, `sh:in`, `sh:lessThan` | types, enums and field comparisons on one record | anything needing external data |
| Pydantic / application layer | field validators + model-level checks | anything you can code, including cross-source comparisons | cannot be enforced against a write path that bypasses it |
| property graph / DDL | `CHECK`, unique, foreign keys, enum types | enforced at write time, no bypass | complex cross-field logic, fuzzy judgements |

The rule for using the table is to **push down by capability**: what DDL can express must not live in the application (the application always has a bypass), what SHACL can express must not live only in a document (documents do not execute), and what needs another source must stay in the application (the database cannot see the other source). Appendix B gives four runnable versions of one constraint plus a per-item comparison.

Where our five land: C1, C2 and C3 push down completely to DDL (`CHECK` regex, `NOT NULL`, enum types). C4 and C5 stay in the application or SHACL, because they compare fields across a record — DDL's `CHECK` can do it, but nobody wants to maintain it. That choice is itself the trade: **an error the database can block must never depend on the application remembering to block it.**

## What the four strategies cost

This is the chapter's central measurement: same records, only the policy changes.

(Environment and expected numbers: appendix F.)

```bash
python3 -m cbg.degradation --out runs/12-degradation
```

First the 40 injected faults — 24 error-level, 16 warn-level — with the warn path fixed at `mark_uncertain`:

| error strategy | refused | dropped | flagged | admitted as clean |
|---|---|---|---|---|
| `refuse` | 24 | 0 | 16 | 0 |
| `drop` | 0 | 24 | 16 | 0 |
| `mark_uncertain` | 0 | 0 | 40 | 0 |
| `accept` | 0 | 0 | 16 | **24** |

Then the real data, where all 172 violations are warnings, with the error path fixed at `refuse`:

| warn strategy | admitted clean | admitted flagged | refused | dropped |
|---|---|---|---|---|
| `accept` | **400** | 0 | 0 | 0 |
| `mark_uncertain` | 228 | 172 | 0 | 0 |
| `drop` | 228 | 0 | 0 | **172** |
| `refuse` | 228 | 0 | 172 | 0 |

The two tables must be read together, because they measure different things: the first asks whether errors get blocked, the second whether facts get damaged.

The last two rows differ in meaning rather than in numbers. `drop` removes the 172 from the store and the query surface becomes clean — so clean that no record of those 172 companies can be retrieved, and nothing anywhere records that they existed. `refuse` blocks the same 172 while the refusal itself becomes a queryable record: who was refused, by which constraint, on which field. **The same recall loss, one keeping evidence and one not.**

The `accept` row deserves a second look: all 400 rows enter clean, and the 172 disputed ones look identical to good rows in storage. That is not "a lenient policy"; it is deferring a judgement to a consumer who does not exist.

## Three questions instead of a table

No strategy is always right. Ask three questions and the answer narrows:

1. **Can this violation be replayed later?** Yes (data can be refetched or fixed) → prefer refusal; it can come back. No (a one-off backfill, an external source that keeps changing) → refusing loses it forever, so prefer flagging.
2. **Will the consumer read the flag?** Yes (downstream is your own code, with contract tests) → flags work. No (someone else's report, a BI tool reading the table directly, an export leaving the building) → a flag equals `accept`; refusal is better, because at least refusal reaches a log.
3. **Who absorbs a refusal?** Someone (a human review queue, an appeals path) → refusing is fine. Nobody → refusal is a silent lost order, one log level away from `drop`.

Our default: error → `refuse`, with the reason recorded; warn → `mark_uncertain`, with the consumption contract stating that flagged rows may not enter conclusions. That default is not universal; it holds because question two answers "yes" here — the downstream is our own code, with tests guarding it.

## Store the violation as a record

One last implementation detail, and it closes chapter 1's "cannot be re-checked" collapse point.

Every violation record carries four fields: constraint id, kind, field name, and **provenance**. Real output, taken from the committed run:

```json
{"constraint": "C5", "kind": "cross-field", "severity": "warn",
 "field": "registrationStatus", "detail": "entity ACTIVE but registration LAPSED",
 "legalName": "TAI AN TANG GROUP CO., LTD.", "lei": "2138003KKUDFEUMQUR07",
 "span": "case/lei.jsonl:9.registrationStatus", "state": "admitted_uncertain"}
```

`span` is the point: file, line number, field. Anyone who disagrees can jump to that line and look. Without it, 172 flags are a set of counts; with it, every one can be checked.

The cost is real and worth stating: a violation record with provenance is far larger than a counter (172 violations occupy 57,947 bytes of JSONL here; a count takes 8). That storage buys auditability, which is usually worth it under compliance and usually not worth it for pure monitoring — write that judgement into the design document instead of leaving it to whoever is on call next.

## Refusal rate is not a KPI

Last, the place where institutions quietly ruin this. Never make the violation rate a target.

It moves with four things at once: data quality, constraint width, severity levels, and repair practice. Treat it as a KPI and the rational response is to adjust the last three — downgrade warns to accepts, widen the constraints, add automatic repair. All three improve the number while data quality stays exactly as it was. Worse, it rewards not writing constraints at all: a constraint that does not exist never fires.

Three metrics are harder to game:

- **Attributed violations** — every one points to a constraint, a field and a `span`; unattributed rows do not count.
- **False-refusal count** — records refused but judged legal on human review. Only a human can produce this number, so it is slow, and it is honest.
- **Flag-read rate** — the share of downstream reads that honour `admitted_uncertain`. At zero, the flag strategy equals `accept` in that system.

The first resists fabrication, the second resists collateral damage, the third resists "flagged and ignored". The violation rate can stay as a diagnostic entry point; it cannot be the scorecard.

Everything in chapter 12's two tables is decided by the 19 lines below. No other branch, and no repair path.

## Key implementation: the entire logic of four strategies

Everything in chapter 12's two tables is decided by the 19 lines below. No other branch, and no repair path.

<!-- code: cbg/validate.py#decide -->
```python
def decide(record: dict, violations: list[Violation], policy: Policy) -> Decision:
    errors = [v for v in violations if v.severity == "error"]
    warns = [v for v in violations if v.severity == "warn"]

    if errors:
        strategy = policy.on_error
        if strategy == "accept":
            return Decision(True, "admitted_uncertain" if warns else "admitted", violations)
        return Decision(False, "refused" if strategy == "refuse" else "dropped", violations)

    if warns:
        strategy = policy.on_warn
        if strategy == "accept":
            return Decision(True, "admitted", violations)
        if strategy in ("refuse", "drop"):
            return Decision(False, "refused" if strategy == "refuse" else "dropped", violations)
        return Decision(True, "admitted_uncertain", violations)

    return Decision(True, "admitted", violations)
```

First, `errors` is tested before `warns`, so once a record carries one error-level violation its warnings never affect the outcome — the mechanism by which C5 (a warn) never refuses anything. Second, the `accept` branch returns `admitted_uncertain` when warnings are present: accepting does not mean pretending nothing happened, it leaves the uncertainty in the state. Third, nothing here repairs a record; repairing it would destroy the evidence.

There is also a consequence: because checking and deciding are separate, the same records can be replayed under different policies, which is the only reason both tables exist. Had `decide` quietly fixed values, the price of refusing versus flagging could never have been measured.

## Chapter summary

1. Each of the five kinds covers one class of failure; the kind matters more than the count, because it tells you what protection you bought.
2. Zero firings on real data does not mean useless, and 172 firings do not mean useful: the first means the source already excludes that class, the second may be recomputing a published flag.
3. Severity follows from whether the value could be legal, not from preference: errors may refuse, warnings may only flag, and a wrong level makes every later decision wrong.
4. The four expressions push down by capability: block in the database what the database can block, and keep cross-source judgement in the application.
5. Four strategies, four products: `refuse` keeps evidence, `drop` keeps none, `mark_uncertain` depends on the consumer, `accept` defers to nobody. The default belongs in a contract, not in a comment.

## Exercises

**Judgement.** Promoting C5 (entity ACTIVE with a lapsed registration) from warn to error would refuse 172 real records. Write down the first observable business effect, then explain why it is harder to notice than an accuracy drop.

**Hands-on.** Add a sixth constraint to `cbg/schema.py`: the address country must agree with the jurisdiction's country part. Run it on the real data, then decide whether it is error or warn and write down the criterion you used. If it fires zero times, work out what that tells you.
