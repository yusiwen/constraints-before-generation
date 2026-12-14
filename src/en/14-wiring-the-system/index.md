<!-- status: draft -->

# Chapter 14　Wiring It Into the System

> **Thesis**: Where the relational store, the similarity index and the graph end. Tenancy, permissions, incremental updates and delete propagation — without them the ontology is an offline file.
>
> **Deliverable**: A wiring diagram, one worked incremental update, and a count of what a delete leaves behind

## The wiring diagram

```text
        GLEIF / OFAC  (source, pinned per batch)
                 |
                 v  extract + validate  (chapters 11, 12)
        +------------------+   owns every field
        |   relational     |<-- decisions, audit rows: the only fact source
        |  400 entities    |
        +--------+---------+
   rebuild /     |  propagate delete + tenant
                 v
   +-------------------------+---------------------------+
   | similarity (vector)     | graph (name -> LEI)       |
   | 640 entries             | 453 name nodes, 545 edges |
   | copies the name         | copies the name           |
   +-------------------------+---------------------------+
```

All three stores are built in one run, which takes 4.26 ms, and hold 400 entities plus 240 alias rows, 640 copy entries, and 453 nodes over 545 edges respectively. **Ignore the milliseconds** — the reason is in the last section.

One reading of the diagram: **only the top store owns a field, and "owns" means changing that field is one row there.** The two below are copies; each copied the name to answer one query. Having copied it, each is now responsible for staying consistent with the source — or for being rebuildable at any moment.

## What each store is for

| Store | The question it answers | What it will not do | Used for here |
|---|---|---|---|
| relational | what are this LEI's fields, and who ruled on it | no fuzzy name matching | source of truth + audit rows (chapters 5, 12) |
| similarity (vector) | who does this name resemble | knows nothing about tenants, has no foreign key | name candidates (chapter 9's Q1) |
| graph | which entities does this name resolve to, in how many hops | aggregation is slow (chapter 9's Q4) | alias resolution (chapters 8, 9) |

Reading the three rows together shows one thing: **none of them is mandatory.** The diagram has three because chapter 9's measurements gave a division of labour — the graph wins on multi-hop and loses on aggregation; the vector index wins on fuzziness and loses because it knows nothing about the facts. **The difficulty in wiring was never "how many stores", it is "what did each store copy, and who answers for the copy".** A system with one store reduces both questions to zero, which is an entirely legitimate choice.

## What failed wiring looks like

Four symptoms, none of which raises an error — each just answers wrongly, and all four are where this chapter's numbers come from:

1. **Searching finds a deleted company**: the source deleted, the copy did not (row one of the table below, 2 residuals).
2. **After a rename, two places disagree**: a rename touches six places, miss one and it stays stale (rename: 2/2/2).
3. **Tenant B sees tenant A's record**: the filter lives in the query, forget it once and one row leaks (1 in each of three stores).
4. **One empty-string lookup returns 93 entities**: normalisation collapses every non-Latin name onto one key (183 entries / 93 entities).

None of the four is a crash. All four are findable and none surfaces on its own — **so they have to be turned into recomputable numbers, or they will only show up in a customer complaint.**

## Who owns which field: two changes, two prices

Measure two real changes and see how many rows each store has to touch:

| Change | relational | similarity | graph |
|---|---|---|---|
| status `ISSUED → LAPSED` (`2138003KKUDFEUMQUR07`) | **1** | 0 | 0 |
| rename (`21380022TACOY72IBX08`: `…(QDII)` → `…(QDII) HOLDING`) | **2** | **2** | **2** |

The first row is the whole benefit of this wiring: **changing a field only the source owns costs one UPDATE.** No copy holds `registrationStatus`, so none has to move.

The second row is its whole cost: the name was copied twice, so a rename touches six places — and those six are not in one transaction. In production, that is exactly where "we renamed it and search still returns the old name" comes from.

So the rule of the boundary is not "all three stores must agree", it is **which copy is unnecessary**. The rename gives an operational test: **ask how many stores copy this field; more than one is a synchronisation point you now maintain.** Whether to pay for it depends on what that store's question is worth — the graph copies the name because it has to answer "who does this name resolve to", and it does not copy the status, because it never has to answer that.

## Tenancy: the filter belongs in every store's query

Tenant A holds 300 records, tenant B holds 100 (B is jurisdiction `DE`). Take a name that belongs to A and query all three stores as B:

| Store | Returned with the filter forgotten | Returned with the tenant |
|---|---|---|
| relational | 1 | 0 |
| similarity | 1 | 0 |
| graph | 1 | 0 |

All three leak one row. That is not a bug in any one store — **it is the direct consequence of tenancy being a query parameter rather than a property of the data model**: putting the filter in the query requires every query to remember it. Forget one, leak one.

This is chapter 12's discipline generalised: **put the constraint on the data (a `tenant` column), not on the caller's diligence.** Here that means making it a column and giving every query function a `tenant` parameter with no default, so it actually has to be passed. That still does not stop somebody passing `None`, so a real deployment needs one more layer (row-level security, or one database per tenant). This chapter does not pretend to have that layer; it only counts the cost of forgetting once.

## Normalisation: the copies collapse non-Latin names onto one key

This number matters more than the table above.

The copies key on `normalize_name`, which keeps Latin letters only. Every Cyrillic or CJK name therefore normalises to **the empty string**:

| Quantity | Value |
|---|---|
| copy entries | 640 |
| of which normalised to empty | **183** entries, **93** entities |
| edges sitting on the empty key in the graph | 93 |
| entities returned by `find("")` (no tenant filter) | **93** |
| the same query as tenant B | 1 |

Two things happen at once. First, **93 unrelated entities share a single key in the copies**, so any lookup on the empty string returns all of them. Second, that key is **cross-tenant**: tenant B should not see A's 92 entities, and one unfiltered empty-string lookup returns them all.

This is the same hole as chapter 9's 92 empty alias rows, except there we skipped it and here it becomes a node in a graph. **Normalisation is part of the wiring, not a preprocessing detail**: the key a copy is built on decides whether the copy can be trusted. There are only two fixes — refuse empty keys at load time, or keep non-Latin letters in the normaliser.

## Delete propagation: three approaches, three sets of residuals

Delete one entity (`21380052EDE2C3IEYR60`, 5 names) and count what each store still answers:

| Approach | Rows deleted | Still findable afterwards | Audit rows |
|---|---|---|---|
| source only (the first wiring anyone writes) | 5 | relational 0 / similarity **1** / graph **1** | **0** |
| all three stores together | 5 + 5 + 3 = **13** | 0 / 0 / 0 | 1 |
| no propagation, rebuild the copies from the source | 1,177 rows re-indexed | 0 | — |

The first row is the most common wiring result: the source deleted, the two copies still answer. **A deleted company still appears in search**, and the graph still has a name node pointing at it. Whoever finds it will not know it is a ghost — they will think the company is still there.

The third row re-indexes 1,177 rows, where propagation touched 13. **Propagation is cheap and rebuild is expensive, but rebuild is trustworthy.** So this section's conclusion is not "always propagate"; it is **you may skip propagation, provided the copies can be rebuilt at any time.** Choose propagation and you accept that it is not cheap and easy to miss — every new copy is one more place to forget.

The second row also carries a zero: a delete with no audit row. **A delete with no audit row cannot be told apart from data that never arrived.** In the latter you lose the data; in the former you lose the explanation — and in a report the two look identical. That is why the `reason` parameter in `propagate_delete` is not decoration.

## Who may delete: the permission lives in the store that owns the record

The order of those three things also settles where the permission belongs: **only the store that owns the record may perform the delete**, and the copies are notified. The audit row has to be in the same transaction as the record; split the delete permission from the audit row across two stores and you get another "forget once, leak once".

An operational rule: a delete request is written to the source first (record plus reason), and the source then notifies the copies; copies may not be deleted from outside. **What a copy receives is a notification, not a command** — that distinction is what keeps a copy always rebuildable.

## The propagation code

<!-- code: cbg/wiring.py#propagate_delete -->
```python
def propagate_delete(rel, sim, graph, lei: str, reason: str) -> dict:
    """Delete in all three stores, and write the tombstone row in the store that owns the record.

    Three calls and a reason. The reason is not decoration: a delete with no audit row cannot be
    told apart from data that never arrived, and the next person reading the report has no way
    to know which of the two happened.
    """
    return {
        "relational": rel.delete(lei, reason=reason),
        "similarity": sim.delete(lei),
        "graph": graph.delete(lei),
    }
```

Three calls and a reason, nothing more. **It is so simple there is nowhere for it to go wrong except in omitting a call** — and omitting a call is precisely the residual the first row above counted.

## When the ontology really is just an offline file

The opening sentence deserves a decidable form. Three yes-or-no questions:

1. **After a delete, do all three stores return nothing?** If you have tried it and the answer is "they still answer", it is an offline file today.
2. **How many places change when one field changes?** If you cannot answer with a number, nobody owns that field.
3. **Does the same query run as two tenants return the same thing?** If so, tenancy lives in the documentation, not in the data.

Answer all three and the diagram gets a position called "now". **None of the questions needs a new tool**; they need somebody to actually run them — which is why this chapter's module exists: to turn the three into one `python3 -m cbg.wiring`.

An easily missed corollary: **an offline file need not be unused.** It may be queried daily and its results read, with **no write ever reaching it** — which is what "offline" means here: read a lot, cannot change. Chapter 20's exit signals do not include this one, because it is a pre-build symptom (chapter 4's six tests), not an operations one.

## The order of wiring

The order matters; reversed, you pay twice:

1. **Build the source first**, including the `tenant` column and the `audit` table — not after the copies appear.
2. **Decide the copies' key** (a normalised name here), and first ask what that key collapses together (183 entries / 93 entities is what came back).
3. **Add copies, one reason each.** The vector index answers fuzziness, the graph answers multi-hop — a reason means a chapter-9-style comparison number.
4. **Write propagation last**, because only now do you know how many places there are to forget.

Step 1 is the one most often skipped and the most expensive: adding `tenant` and `audit` later means rewriting every existing query, with "which queries were missed" answerable only from memory. **Wiring is not connecting three stores; it is deciding who owns what, and then who copies what.**

## Why the numbers here are counts, not milliseconds

Every figure in this chapter is a row or entry count; the only timing is the 4.26 ms to build three in-memory stores. That is a trade, not laziness:

- **counts travel to another machine, milliseconds do not.** 4.26 ms is mine, on these three in-memory stores; on another box or on Postgres it means nothing;
- **the number of residuals has nothing to do with latency.** One row still findable after a delete is 1 in any implementation — it is a wiring defect, not a performance figure;
- chapter 15's latency ledger only compares within one machine, one dataset, one definition. Nothing here needs that kind of comparison.

**When you only need to know whether it is right, do not report milliseconds; when you want to compare two implementations, first prove they answer the same question** (chapter 9's three-arm lesson).

## A question to take into the review

Wiring is hard to review because it looks like infrastructure and there is nothing to object to. One question makes it concrete:

> **"Delete one record now, then check all three stores, and tell me how many times it comes back."**

The virtue of this question is that it demands a demonstration rather than an opinion. The demonstration has two outcomes: `0 / 0 / 0`, or a residual. The first means propagation is right (or the copies can be rebuilt); the second means **the delete was never wired through** — and this kind of residual never surfaces on its own at small data volumes.

The same shape, second question:

> **"Run that query as another tenant: does the result change?"**

Together the two compress this chapter's four tables into two sentences anyone can ask in a meeting. **The test of a wiring is not how complete it is but whether one demonstration can overturn it** — and this chapter's module runs all three demonstrations at once.

## Run it yourself

```bash
python3 -m cbg.wiring --out runs/14-wiring    # three stores, two deltas, three delete arms
```

Artefacts in `runs/14-wiring/`: `metrics.json` and `report.md` (row counts per store, the tenancy table, the empty-key counts, two deltas, three delete arms with residuals and audit rows).

Porting it, change three things: how tenants are cut (by jurisdiction here), what key the copies use (a normalised name here), and what the delete reason field is called. **The other four tables copy over as they are.**

## Exercises

**One, judgement.** Someone proposes dropping the graph and putting the `name → lei` map into the source. Work through this chapter's three tables: after removing the graph, how many rows does a rename touch? Do residuals after a delete still appear? Does the empty-key hole survive? If all three improve, why does this chapter still keep the graph?

**Two, hands-on.** Replace `normalize_name` with a version that keeps non-Latin letters (strip punctuation and case only, no character filtering), rerun `cbg.wiring`, and record how the four numbers in the `normalization` section move. Then answer: **after changing the normaliser, do the three 1s in `isolation` change? Why?**
