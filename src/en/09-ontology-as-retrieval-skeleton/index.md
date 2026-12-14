<!-- status: draft -->

# Chapter 9　The Ontology as Retrieval Skeleton

> **Thesis**: Typed nodes and edges answer questions only a graph can answer; the same machinery makes other questions slower and more expensive. A division of labour, not a religion.
>
> **Deliverable**: A division-of-labour table, and one query that genuinely needs multiple hops — with three implementations and measured costs

## "Put it in a graph" is a means, not a problem

Discussions about graph databases usually start with products: which engine, how to model, whether OWL. This chapter starts the other way — **list four questions first, then ask which way of asking is cheapest.**

Four questions, ordered by hop count:

- **Q1**: which aliases does this LEI declare? (one lookup)
- **Q2**: which jurisdiction does the entity behind this alias sit in? (one hop)
- **Q3**: can one entity's alias also reach a *second* entity — i.e. can the same string resolve to two different legal entities once sources are joined? (three hops)
- **Q4**: what is the lapse rate per jurisdiction? (aggregation)

Q3 is the chapter's multi-hop question: the collision exists only **on the path**, and no single table answers it.

Same data (400 entities, 19,635 listing entries, 240 alias rows), three implementations per question:

| Question | Answer | Naive join (work / ms) | Indexed join (work / ms) | Graph walk (work / ms) |
|---|---|---|---|---|
| Q1 single node | 1 | 400 / 0.076 | 1 / 0.002 | 2 / 0.002 |
| Q2 one hop | 1 | 400 / 1.208 | 1 / 0.005 | 1 / 0.005 |
| Q3 three hops | 0 | 59,200 / 166.744 | 148 / 0.442 | 161 / 0.507 |
| Q4 aggregation | 5 | 400 / 0.149 | 1 / 0.047 | **40,985 / 1.910** |

All three implementations must return the same answer, and `graph_query.py` contains an assertion that stops the program when they do not. That assertion caught two real bugs while this chapter was being written, described below.

## Three hops: why it needs a path, and why the graph is not faster

Q3's shape: entity → (declares) → alias → (same name) → another entity. The collision exists only after walking that path — **the alias is not wrong, the entity is not wrong, the link between them is.**

The naive join costs 59,200 comparisons and 167 milliseconds. With an index it is 148 lookups and 0.44 ms. The graph walk is 161 adjacency accesses and 0.51 ms.

**Graph and indexed join are the same order of magnitude; the graph is even marginally slower.** That result deserves repeating: the graph's value is not speed but **the path can be written down**. With an indexed join, Q3 is "for every alias row, look up the directory" — the path lives implicitly in the loop. With a graph, you write `name → entity`, and the path is the code.

So "a graph can answer what a relational store cannot" is imprecise. Precisely: **a graph makes a multi-hop question look like itself in code**, while a relational store makes it look like nested loops. For a one-off question the loops are fine; for paths that get expressed and revised repeatedly, legibility is itself the cost being paid.

<!-- code: cbg/graph_query.py#three_hop_collisions -->
```python
def three_hop_collisions(ctx: dict) -> tuple[int, int]:
    """The multi-hop question, as a traversal: does an alias reach a second entity?

    entity -> alias node -> entity. No single table answers it, because the collision
    exists only along the path; an indexed join answers it with two lookups per alias, a
    graph answers it by walking, and the engine only changes where the loop lives.
    """
    collisions = 0
    work = 0
    for lei, names in ctx["aliases_of"].items():
        for name in names:
            key = normalize_name(name)
            if not key:
                # A name that normalises to nothing matches every entity whose own name
                # collapses the same way: 8,464 "collisions" that are one data defect.
                continue
            for kind, value in ctx["graph"][("name", key)] | ctx["graph"][("alias", key)]:
                work += 1
                if kind == "entity" and value != lei:
                    collisions += 1
    return collisions, work
```

## 8,464 becomes 0: the first answer from a multi-hop query was a trap

The first run of Q3 answered **8,464** — a number that looks exactly like a serious finding. Digging in, almost all of it came from one cause: **92 alias rows normalise to the empty string**, and the empty string equals every entity whose own name collapses the same way. Every empty alias therefore "collided" with the 91 entities whose names collapse.

Excluding the empty keys, the real cross-entity collision count is **0**.

Two lessons.

**First: multi-hop queries amplify dirty data.** One defect in one hop is one bad record; after three hops it is a product. 8,464 is roughly "how many empty names" times "how many entities an empty name matches", with nothing to do with real entity collisions. **Any three-hop number should be asked where its magnitude comes from before it is believed.**

**Second: this is the affirmative case for an ontology as the skeleton.** If chapter 2's C2 (exactly one non-empty legal name) had been enforced at ingest, those 92 alias rows would never have entered the graph — **constraints come before queries, because queries are a bad place to pay for the previous step's defects.** A graph is not magic; it faithfully propagates the last step's error into the next one.

A note on tense: that 8,464 was produced by this code, not copied from anywhere, and the line that turned it into 0 is the `continue` you just read. **A query that gives two answers under two definitions has to publish both**, or the reader only ever sees the flattering one.

## "Skeleton" means candidate set, not answer

The title needs one clarification, or it reads as "use a knowledge graph for vector search".

Skeleton means: the ontology states **which edges to walk** and **which fields may filter**. It does not produce answers; it produces candidates. Chapter 8's 239-positive / 300-negative experiment is built exactly that way — shared tokens shrink 400 entities against 19,635 listing entries to a few thousand candidates, and judgement happens inside that pool. Recall is capped at that step: a correct answer absent from the candidate pool cannot be recovered by any precision downstream.

That is why the cost numbers in this chapter are worth computing: **every filter in the skeleton stage moves the ratio between recall ceiling and compute.** Filtering by jurisdiction cuts the candidate set by three quarters and permanently loses every record whose jurisdiction is wrong; not filtering triples the scan per query. Both costs are real, one must be chosen, and the only admissible basis is an evaluation — never "graphs look more professional".

## Aggregation: the graph is slower and more expensive here

Q4 asks for the lapse rate per jurisdiction. It has nothing to do with graphs: scan every entity, group by a field, compute a ratio.

- Relational: one pass over 400 rows, 0.15 ms;
- Indexed: the index does not help aggregation, but nothing has to be moved into a graph either — 0.05 ms;
- Graph walk: **40,985 operations, 1.91 ms** — visit nodes, read fields back, then aggregate.

Two orders of magnitude worse. The reason is plain: a graph is good at "follow the edge to the next node", while aggregation is "look at one field of every node" — precisely what a graph is worst at. Move that workload in and you get a slower, costlier system that also has to keep two copies of the data consistent.

## Three question types that get pushed into a graph, and get slow

Besides aggregation, three question types get pushed into graphs and then get slow.

**Full-text search.** Graph engines rarely ship a decent text index, so "find an entity by fuzzy name" degenerates into traversal. Chapter 8's shared-token candidate generation is one inverted-index column in a relational store; in a graph you build it yourself.

**Single-table filters.** "List every LAPSED record" is a `WHERE`, not a traversal. In a graph it becomes enumerate-nodes, so the cost goes from "one scan" to "one scan plus a property read per node" — that is exactly where Q4's 40,985 operations come from.

**Counting and ranking.** "Which jurisdiction lapses most" needs every node read and then sorted. A graph can do it, with no advantage, on a memory layout that is not built for sequential reads.

Those three reduce to one sentence: **a graph is good at "where can I get to from this point", bad at "how many of everything satisfy a condition".** Move the latter in and you get a system that is slower and has two copies of the data to keep in step.

## The three things that are expensive when you do adopt one

Every number in this chapter is query cost. The expensive parts of putting a graph into production are elsewhere — and these three are experience rather than measurement in this repository, so they get their own section and a label.

**Dual writes and consistency.** The relational store remains the system of record (transactions, constraints, backups); the graph is a derived view. Every write then has to keep both consistent, and "the derived view is 30 seconds behind" is usually unacceptable in risk work. The fix is either synchronous dual writes (doubling write latency) or a change stream (one more piece of infrastructure and its monitoring).

**A permission model to rebuild.** Row- and column-level permissions are defined per table in a relational store; in a graph they must be defined per node and per edge — and a path query crosses permission boundaries that used to be separate. "Who may see this edge" is a much harder question on a graph than on a table.

**Schema evolution.** Adding a column to a table is backwards compatible; adding an edge type in a graph widens the semantics of existing queries (what used to reach in two hops now reaches in three), so the same query returns different answers across versions — **which is the same trap as this chapter's 8,464 collapsing to 0: query meaning drifting with data shape.**

None of those three is a reason not to adopt a graph. They are the bill. The division table answers "is it worth it"; these three answer "can you afford it".

## The division-of-labour table

Three questions decide placement, asked in order:

| Test | If yes | If no |
|---|---|---|
| Does the answer live on a **path** rather than in a row? | a graph has something to say | the relational store is enough |
| Is the path length **variable** (1 to N hops)? | the graph wins clearly (relational needs a recursive CTE) | fixed depth: an indexed join does it |
| Is the workload mostly **aggregation** (group, ratio, rank)? | the relational store wins clearly | the graph can carry it |

Together: **variable-length multi-hop → graph; fixed-hop and aggregation → relational store; both → keep both, do not move the data.**

That is also why this book's case never adopts a graph engine: three of four questions are fixed-depth or aggregation, and the one three-hop question costs 0.5 ms on 400 records — **the scale has not reached the point where changing engines pays.** When does it? When variable-length path queries become the main load, or when the same path gets re-expressed in five places. Both conditions are observable; neither requires a guess.

## When to recompute this table

The table is not permanent. Three observable signals say it is time again:

- **The path-length distribution moved.** If 90% of queries are fixed two-hop, graphs still do not pay; if a query appears that must recurse to unknown depth, they start to.
- **The repetition changed.** The same path implemented in three or more places is the signal to make it one declaration — the same idea as chapter 5's reference surface.
- **The volume changed.** Q3 costs 0.5 ms on 400 records; at 4 million, the naive join goes from 167 ms to half an hour while the indexed join and the graph stay linear. The switch point is that knee, not a technology trend.

None of the three requires a graph engine to observe, which is the practical gift of this chapter: **you can postpone the graph, but measure these three numbers now.**

## One assertion you have to run yourself

The assertion in `graph_query.py` deserves its own paragraph:

```
graph_query: Q3_three_hops disagrees across arms: {'naive_join': 8464, ...}
```

It caught two things while this chapter was written. One was **the graph arm missing legal-name edges** — only alias edges were built, so the three-hop arm undercounted by 1,380 against another arm. The other was **the index arm indexing legal names only**, so alias queries returned 0 for Q2.

Both were the same class of error: **three implementations silently answering different questions.** A performance comparison only means something when the answers agree, and that premise does not hold itself up — it needs an assertion. The rule generalises to any "A is faster than B" claim: **first prove A and B answer the same question, then compare times.**

## One sentence

**Every question a graph can answer, an index join can answer too; the graph's real contribution is writing a path as a path.** So the question is not "should we adopt a graph" but "in my workload, how much is variable-length path queries and how much is aggregation". This chapter's four rows are the first measurement of those two shares: on the three-hop question the graph ties with the index join (0.51 against 0.44 ms) and on aggregation it is two orders of magnitude slower (40,985 operations against 400). On this data the answer is not to change engines — and that conclusion is computed, not a preference.

## Run it yourself

```bash
python3 -m cbg.graph_query --out runs/9-graph-query   # four questions, three implementations each
```

The artefacts land in `runs/9-graph-query/`: per-question answers, work and time for all three arms, and the consistency assertion's verdict. If the arms disagree the command fails and writes no report.

## Exercises

**One, judgement.** "Find every entity that shares at least one alias with a sanctioned entity and whose own registration status is LAPSED" — how many hops is that? By this chapter's table, does it belong in a graph or a relational store? If the data grows from 400 to 4,000,000, does your answer change?

**Two, hands-on.** Delete the `if not key: continue` in `three_hop_collisions`, rerun, and watch the answer go from 0 to something large and `work` go up with it. Then explain in chapter 12's language: is that line a constraint or a patch? If it is a patch, where should the real constraint have been written?
