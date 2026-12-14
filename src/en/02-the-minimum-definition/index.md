<!-- status: draft -->

# Chapter 2　The Minimum Definition

> **Thesis**: Four constructs are enough: classes, relations, constraints, instances. The TBox/ABox split matters because it decides which changes cost a schema migration and which cost a data edit.
>
> **Deliverable**: One decision table covering taxonomy, controlled vocabulary, graph schema, JSON Schema and ontology — plus a leave-one-out experiment showing there is no decoration among the five constraints

## "Minimum" has two readings, and only one can be checked

Reading one: as few concepts as possible — just enough to express your business. That reading cannot be verified, because "just enough" has no test, and everyone can claim they are over the line.

Reading two: **remove any one piece and some fault gets admitted silently**. That reading can be turned into an experiment: build faults, remove a constraint, count the silent ones. The second half of this chapter is that experiment, because it is the only reading that runs on someone else's machine, and the only one that can be contradicted.

A note on vocabulary: the book says "ontology" sometimes and "constraint layer" other times, meaning the same object. It does not use `schema`, because in most teams that word means table structure, which is exactly the thing this book asks you to move one level up — not the fields, but the statement of what does not count.

## Four constructs, on one page

Anything that deserves the name comes apart into four kinds of part:

- **Classes**: this book has three — LegalEntity, Listing, Alias. Three is enough because the case has two sources.
- **Relations**: `hasAlias` (entity → alias), `matchedTo` (legal entity → listing entry, across sources), `supersedes` (version → previous version). The first two appear in chapter 8; the third belongs to chapter 13 and is not implemented.
- **Constraints**: five, tabulated below. This is the only construct that carries truth value — classes and relations merely name things, and only a constraint says what does not count.
- **Instances**: 400 legal-entity records, 19,635 listing entries, 20,233 alias rows.

The three classes are not arbitrary. They map exactly onto the case's three tables: the registry, the sanctions list, and the alias relation between them. Had the case been a supply chain (orders, invoices, receipts) the number would change; the number of constructs would not. Classes are "how many genuinely different tables do you have", never "how many nouns does the business use". Translating the business landscape into classes directly is the most common way these projects fail: forty classes, not one of which can be violated.

Of the four constructs, only constraints carry truth value. That sentence is worth pausing on: an "ontology" made only of classes and relations, however well drawn, cannot be violated, and therefore cannot be proved by any evaluation. It is why chapter 1 made "can be violated" the entry ticket.

## Five, one sentence each

| Constraint | Kind | Severity | The sentence it can say | Fires on real data |
|---|---|---|---|---|
| C1 | type | error | an LEI satisfies ISO 17442 shape and check digits | 0 |
| C2 | cardinality | error | every entity has exactly one non-empty legal name | 0 |
| C3 | range | error | status values and country codes come from closed sets | 0 |
| C4 | temporal | warn | a registration update cannot precede its creation | 0 |
| C5 | cross-field | warn | the two status fields cannot contradict each other | 172 |

One column in that table is easy to skip: **severity**. C1–C3 are errors, C4 and C5 are warnings. That was not casual. Promoting C5 to error would refuse 172 records, 43% of the 400 (measured in chapter 12). Writing a constraint is one line; deciding its severity decides the fate of the whole batch, and that decision has to be answered by "how many of the records it refuses are legitimate", never by "I'm fairly confident".

The shortest one is C2: six lines, quoted in full below. It is the template for every constraint in the book — take one field, say something a machine can decide, emit a violation carrying the field path when it fails, never repair, never guess.

<!-- code: cbg/schema.py#c2_cardinality_legal_name -->
```python
def c2_cardinality_legal_name(r: dict) -> list[Violation]:
    """C2 (cardinality): exactly one legal name. Aliases are a different relation."""
    out = []
    if not (r.get("legalName") or "").strip():
        out.append(_v(C2, "legalName", "legal name is empty"))
    return out
```

Note the `(r.get("legalName") or "").strip()` chain: it handles three kinds of emptiness — a missing field, a `None` value, and a value that is nothing but whitespace. All three occur in this data. The registry occasionally has an entity whose legal name has not been filed yet (only an LEI exists); JSON `null` and the empty string get mixed during export; and whitespace left over from CSV conversion makes `if r["legalName"]` true while making every downstream comparison unequal.

## TBox and ABox: changing one side costs three orders of magnitude more

TBox is the model (classes, relations, constraints); ABox is the instances (actual records). In a textbook this distinction is a taxonomy. In engineering it is a price tag.

**Change the TBox**: add one constraint in `schema.py`, rerun the 400 records, 0.9 milliseconds, artefacts under `runs/`, recompute the chapter's numbers. The cost is one commit.

**Change the ABox**: refetch the data. Appendix D spells out the consequence — chapter 1's 202, 91 and 11-of-12; chapter 8's three-arm table; chapter 12's 16-cell matrix; chapter 16's 40/0/24/16; chapter 19's five antipatterns. All of them stop being true. The cost is rewriting half the book.

A concrete case. Suppose in three months someone requires that every LEI record reflect status changes within 24 hours. If that rule lives in the model, you add a comparison against `lastUpdateDate`, rerun, and read how many records it refuses. If it lives in an ETL script, you go looking for the script — and it has probably been copied into a second source, a third colleague's notebook, and the three copies disagree. That is not hypothetical; it is chapter 19's fifth antipattern in another costume: one judgement scattered across several places, each calling itself authoritative.

So "does this rule live in the model or in the data" is not a matter of taste. A rule in the model replays on every data update. A rule in the data (hard-coding "GB fund names must end in FUND" inside an ETL job) will miss the next records, or get copied to a third place by the next person. Chapter 4's card calls this "which layer should the rule live on".

## The five-way decision table

Taxonomy, controlled vocabulary, graph schema, JSON Schema and ontology get mixed up constantly. The difference is not expressiveness; it is **which part of it a machine can decide is false**.

| Form | Classes | Relations | Constraints | Violations decidable | What changing it touches |
|---|---|---|---|---|---|
| Taxonomy | yes | only is-a | no | no | one word list |
| Controlled vocabulary | enumerated values | no | no | no | one value list |
| Graph schema | yes | yes | partly (uniqueness, required) | yes | the graph's schema |
| JSON Schema | yes (weakly) | no | yes (structural) | yes | one schema file |
| Ontology (as used here) | yes | yes | yes (incl. cross-field, temporal) | yes | model file plus an evaluation rerun |

How to use it: ask first whether any sentence you need to say can be decided false by a machine. If none can, you do not need an ontology — you need a document or a value list, and engineering budget should not pay for a word list. If one can, ask whether the sentence is about one record or about records relating to each other; JSON Schema usually covers the first, and only the second needs the ontology row. Then read the last column: does changing it require rerunning an evaluation? If no, it is configuration. If yes, it is a model.

An objection worth answering here: database constraints, foreign keys and ETL checks can do all of this. Whatever they can do, they should do — chapter 6 is entirely about that boundary. The ontology keeps only the three things a database cannot express: cross-source identity, temporal reasoning across records, and the auditability of which rule version produced a conclusion.

## Minimality: leave-one-out, not argument

"Is five too many" and "is five too few" are answered by one experiment: remove a piece, count how many faults become silently admitted.

The method: take the records that pass every constraint, break exactly one thing in each, producing 40 faults (8 per kind); then remove one constraint at a time, rerun the 40, and count the ones that now produce no violation at all.

| Removed | Kind | Silent faults | Which kind was lost |
|---|---|---|---|
| C1 | type | 8 | type only |
| C2 | cardinality | 8 | cardinality only |
| C3 | range | 8 | range only |
| C4 | temporal | 8 | temporal only |
| C5 | cross-field | 8 | cross-field only |

Every removal costs exactly 8, and only its own kind. The 5×5 "fault kind by constraint" matrix is the identity matrix: no constraint is doing another's work.

The method has a circularity I have to admit: the faults were built to match the five kinds, so of course the five kinds catch them. What it proves is "there is no overlap and every constraint is working", not "five kinds cover the real world". The second claim needs different evidence — not injected faults but things that actually happened. The book has 30 such samples in `bad_samples/`, six of them classed `baseline_bug`: mistakes this layer really made in batch 0, such as the normaliser collapsing 91 names to the empty string. Four of those six are caught by none of the five constraints, because their fault sits outside the constraints — in the normalisation step.

Both directions were computed: **no decoration** (every removal costs) and **no gap** (no fault in the 40 is unowned), with the caveat above attached to the second.

## Three things outside the five

Equating "ontology" with these five constraints loses three things, each with its own chapter:

- **Identity**: "are these two records one entity" is not a truth inside a record but between two. It needs aliases, similarity and thresholds; chapter 8 measures it with 239 mechanical positives against 300 negatives, where `jaccard_0.5_v3` reaches precision 1.000 and recall 0.305.
- **Provenance**: which data version and which rule produced this conclusion. That is ontology metadata, not a constraint.
- **Relations and levels**: an umbrella fund and its sub-funds, a rename versus an alias — the edge between two entities can be wrong. Chapter 19's first antipattern is exactly this: a completeness check caught 40 of 40 injected faults and 0 of 227 renamed records.

All three share one property: their truth does not live inside a single record, so the five constraints cannot reach them structurally. Force them into the constraint layer and it starts referring to other records, to prior versions, to external sources — at which point it is no longer a constraint layer but half a database. The book's choice is to give each its own layer, and the price is that each layer needs its own evaluation.

## Silence is information

The firing counts on 400 real records are **0 / 0 / 0 / 0 / 172**. The first four never fire; the fifth fires 172 times.

It is easy to misread that as "the first four are useless". Backwards: the first four exist for broken data, and they catch 24 of chapter 16's 40 faults. Their silence on real records says this batch is clean along those four dimensions — a conclusion in its own right, and one that can be stated with numbers.

172 has a second layer. Records with `conformityFlag` of `NON_CONFORMING` number 182, which contains all 172 that C5 catches, with 10 more that are "not lapsed and not conforming". In other words: every one of C5's 172 real-data hits was already declared by another field. Its value is not discovering new bad records but **turning a contradiction between two declarations into an event that can be alerted on**. That is where chapter 12's zero-information case comes from, and why the book keeps it: a constraint that finds nothing new is still worth having if it converts an implicit contradiction into an explicit event — but the moment it is presented as a quality metric, it is lying.

A team that writes checks and never counts their firing ends up with rules that look complete and have never once run. Chapter 12's 16-cell matrix exists to separate "does the rule fire" from "what happens when it does".

## Run it yourself

```bash
python3 -m cbg.minimal --out runs/2-minimal    # leave-one-out, the 5x5 matrix, rung cost
python3 scripts/case-stats.py                  # constraint firings on the real slice
```

After running it you should hold four numbers: 40 faults, 8 silent per removal, 0/0/0/0/172 on real data, and the milliseconds per constraint. If they do not line up, your data is not the 2026-12-12 batch (appendix D explains how to tell); if they do, you own this chapter's conclusion instead of having read it.

## Exercises

**One, judgement.** Your team wants to write "GB fund names must contain FUND" as a constraint. Which of the five kinds is it? If it goes into `schema.py`, what happens — count the fund records from chapter 8. If it goes into the ETL, who will know it exists in three months?

**Two, hands-on.** Add a sixth constraint in `schema.py` rejecting legal names containing four or more consecutive spaces. Rerun `python3 -m cbg.minimal` and answer two questions: how many of the 400 real records does it fire on, and how many of the 40 faults does it catch? If both answers are zero, should it stay? Give your reasoning.
