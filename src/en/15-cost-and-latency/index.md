<!-- status: draft -->

# Chapter 15　The Cost and Latency Ledger

> **Thesis**: Extraction cost per thousand documents, expert review hours, p95 of graph queries — kept as a ledger you can take into a budget meeting, not a one-off benchmark.
>
> **Deliverable**: A ledger template and the first real set of numbers — every line carrying its definition and a label, with the unmeasured lines saying why

## A benchmark versus a ledger

A benchmark answers "how fast is it". A ledger answers "what does a thousand documents cost me, and which line moved this month".

The difference is not precision, it is **accountability**: a benchmark expires the moment it finishes; a ledger gets checked by other people. So the ledger's first rule is that every line carries three things — **a number, the definition it was computed under, and a label**. There are only three labels:

- **measured**: produced by this repository; you can rerun it;
- **derived**: multiplied out of a measurement ("per thousand" = throughput × 1000); the multiplication is not itself a measurement;
- **declared**: this repository cannot measure it, so it says why and leaves the number blank.

The third label is the chapter's whole point. A ledger whose every line looks equally solid cannot be audited, and the lines that get challenged in a budget meeting are precisely the ones that were derived without saying so.

## The first ledger

| Line | Value | Definition | Label |
|---|---|---|---|
| validation p50 | 2.32 µs/record | 400 records × 200 rounds, timed per record | measured |
| validation p95 | 2.53 µs/record | same | measured |
| validation p99 | 2.99 µs/record | same | measured |
| validation max | **27.94 µs/record** | same (slowest of 80,000 samples) | measured |
| throughput | 421,592 records/s | single process, best round | measured |
| validation per 1k | 2.37 ms | throughput multiplied out | derived |
| extraction (stub) per 1k | 4.1 ms | labelled format, spans included | measured |
| graph query p95, three hops | 436 µs/call | adjacency walk, 20 rounds | measured |
| graph query p95, aggregation | 1,257 µs/call | same | measured |
| review load per 1k | **430 records** | fired at least one constraint | measured |
| expert review hours | — | no time log exists | declared |
| model tokens and price | — | no model client exists | declared |
| storage per record | 2,308 B | record + violations + spans | measured |

## A conversation the three labels are for

A budget meeting asks exactly these things.

"A thousand documents in six milliseconds?" — yes: validation plus extraction, measured over 400 records × 200 rounds at best round.

"Then why does the quote say three dollars per thousand?" — because that includes model calls, and model calls are a **declared** line in this repository. The three dollars comes from somebody else's ledger; this book neither endorses nor pretends to know it.

"p95 of 1.3 ms, so we can do 800 QPS?" — no. That p95 is a single process, batch mode, with adjacency already in memory. On your request path add network, deserialisation and whatever else shares the box.

Three answers, three labels: **a measurement can be reproduced, a derivation can be rechecked, a declaration can only be cited.** A ledger that mixes them in one column collapses on the first follow-up question, and once it collapses nobody trusts any line in it.

## Reading one: what is expensive is people, not compute

Multiply the top rows out: validation is 2.37 ms per thousand documents, the extraction stub 4.1 ms. A thousand documents cost **six milliseconds of machine time**.

The "review load per 1k: 430 records" line is another order of magnitude entirely: 430 records need a human to look at them and decide whether each is a problem. **Machine cost and human cost differ by five orders of magnitude here**, and most performance discussions only watch the first.

That is not rhetoric. Chapter 12's 16-cell matrix already priced it: make C5 an error and it refuses 43% of the 400 records. Same data, same check, and only the severity differs — and the number of items pushed in front of a person goes from 430 to zero (everything refused, nobody reads) or to 860 (refusals plus flags).

So the line to watch monthly is not latency, it is **review load**: it determines how many people this system needs, and people are what gets signed off in a budget meeting.

## Reading two: p99 is not the tail

Look at the three percentiles: p50 2.32, p95 2.53, p99 2.99 — the tail sits 29% above the median, a suspiciously clean distribution.

Then max is **27.94 µs**, nearly **12× the median**. Among 80,000 samples such a slow record certainly exists (first allocation, GC, scheduler — the cause does not matter).

Two conclusions.

**First, someone who reports only p95 underestimates the tail.** In a 400-record batch, p99 is four records and the maximum is one record — and if that one record happens to be the single call on a critical path (say, "may this record be admitted before go-live"), p99 will not help you.

**Second, the tail is averaged away in batch work and is not in a request path.** This chapter's 400 records run as a batch, so one 28-microsecond record does not move the total. Put the same validation in an online request path and those 28 microseconds are that request's latency. **Same code, two definitions, two conclusions — which is why a ledger must state its definition.**

## Reading three: take storage apart

2,308 B per record reads like "big records". Split it:

| Component | Bytes/record | Share |
|---|---|---|
| the record itself (JSON) | 1,905.9 | 82.6% |
| violation records | 84.3 | 3.7% |
| spans (provenance) | 317.6 | 13.8% |

Three conclusions: the record itself dominates (that is your data, nothing to do); violation records are nearly free (84 B); and **provenance costs 16.7%**.

That last number is the counter-evidence to "we'll add provenance later": on this data, recording the start and end of every value costs a sixth of the storage. Chapter 11 priced the two ways of storing it (offsets only at 0.75× the document, value plus offset at 1.32×); this is where it lands on the actual ledger — **cheap enough that postponing it is indefensible.**

## Per thousand documents, computed honestly

This is the line most easily faked, because "extraction" here has two halves and only one is measurable.

**The structural half is measurable**: render 400 records into labelled documents, parse them back, record spans and missing values — 4.1 ms per thousand. That half is independent of any model and stays whatever model you use.

**The model half is not measurable here.** This repository has no model client. So the complete sentence is:

> 4.1 ms (structure, measured) + tokens per thousand documents and their unit price (model, unmeasured)

The two halves **add**, not multiply — the 95.8% example in chapter 17 multiplies (structural loss × model loss), this one adds (structural time + model time). A pair of numbers easy to swap; do not drop the word when you write it into a ledger.

One more thing worth saying plainly: if someone reports "X dollars per thousand documents" and all you hold is this book's ledger, the only part you can check is the 4.1 ms. **That is not the ledger being incomplete, that is its honest boundary** — it tells you which numbers are real and which ones you have to go and ask about.

## The template's fields

The template matters more than the numbers, because these fields can be copied into any project:

```
line          # line name
value         # the number, with its unit
definition    # the denominator, how the sample was taken, how many rounds
label         # measured | derived | declared
source        # the artefact under runs/, or why it is declared
period        # what period this line covers (monthly ledgers are monthly)
```

Five required fields and a period. Without `definition` a ledger cannot be compared (the same "p95" differs tenfold between batch and online); without `label` it cannot be audited; without `source` it cannot be recomputed; without `period` it cannot show a trend.

This template is also where chapter 17's report section 2 (definitions) comes from: every number in that report should have a matching line here.

## Three orders of magnitude: machine, people, data

Read the ledger sideways and three things sit in different orders of magnitude:

| Resource | Per thousand documents | Magnitude |
|---|---|---|
| machine time | 6 ms | 10⁻³ s |
| human time | 430 records to review | 10² items |
| storage | 2.3 MB | 10⁶ bytes |

They are far apart, and **they will not bottleneck at the same time.** A system is first limited by machine time (the model is slow), then by people (the review queue), then by storage (history and spans accumulate).

The practical consequence: **which resource you optimise depends on which stage you are in.** Spending heavily on storage compression early is waste; optimising p95 while the review queue is already backlogged is money spent away from the bottleneck. And deciding the stage needs no model — only this month's value of those three lines, which is why the ledger is monthly rather than one-off.

## How to open the first ledger

Most teams have no history, so "keep it monthly" becomes "wait until we have data". Three steps fit in a day.

**One: record three lines.** Review load, storage per record, p95 of one critical path. Those cover people, data and machine.

**Two: write the definition, even with one month of value.** The definition written down is what makes next month comparable; without it you will measure differently and conclude "up 40%", wrongly.

**Three: list the unmeasured items.** This chapter's ledger has three declared lines, and they are not decoration — they tell the reader what the ledger covers and where its boundary is. A ledger willing to say "I do not know here" is more credible than a complete-looking one.

## Comparing across machines

Milliseconds change with the machine, so is "p95 was 2.5 µs last month, 3.1 this month" meaningful? Yes, under a different comparison.

**Compare counts, not milliseconds.** Constraint count, review-load count, storage per record, the operation count of a graph query — identical everywhere. Those are the columns that travel; milliseconds are for same-machine trends only.

**Compare ratios, not absolutes.** "Validation is 3% of the path" holds on both machines even when the absolute halves.

**Compare definitions, not results.** If batch size or round count changed, the two months are not comparable — that is not a ledger problem, it is bookkeeping discipline: **a definition change gets its own line, dated.**

Together: the ledger's value is in structure and trend, not in the second decimal place.

## The ledger is kept monthly: which line moves first

A one-off benchmark does not tell you the trend. Keep the same ledger monthly and you can see one line move before another, and the order is itself diagnostic:

1. **The review queue moves first.** Data drift (chapter 13's 0.25% per day) pushes the firing count up before anything else, so human workload changes first;
2. **Storage moves next.** Spans and violation rows grow linearly with record count, and spans grow "one more column per field added";
3. **Latency moves last, and often does not move at all.** A check at 2.31 microseconds per record is still 2.31 microseconds per record when the data grows tenfold — the day it becomes a problem is the day it lands in the online path, not the day the data grew.

So "the system got slower" is usually false in this book's ledger; **either the human queue got longer, or some check was moved onto the request path.**

## A counter-example: putting p95 into an SLA

The most common misuse: **copying the ledger's p95 into an SLA.**

The p95 here is 436 µs for a graph query and 2.53 µs for validation. Put it in an SLA and two things follow.

First, the SLA now covers "this piece of code" while the user experiences the whole path. Second, any machine hiccup or concurrency bump moves p95 — and an SLA is a promise, so movement means breach, and breach means the team starts optimising to restore the number rather than to improve the system.

The distinction is simple: **a ledger describes the past, an SLA promises the future.** The first lets you say "p95 went from 436 to 512 µs because the adjacency graph grew from 400 to 900 records"; the second does not allow reasons, only breaches.

## What the ledger deliberately does not contain

Three absences are as deliberate as the lines that are present.

**No single "cost per document" number.** A blended figure hides which half you are buying, and the two halves have different owners: structural cost belongs to engineering, token cost to whoever negotiates the model contract.

**No quality-adjusted cost.** A cheap extraction that loses 2.25% of records (chapter 11) is not cheaper than a careful one; it is cheaper and worse, and the ledger keeps those two facts in separate rows rather than fusing them into a score.

**No projection beyond one period.** The chapter shows a single period. Extrapolating a quarter from one month is how ledgers acquire fiction; if a projection is needed, it gets its own labelled line and its own stated assumption.

## Three sentences for the meeting

A ledger exists to be spoken. Three numbers are enough:

> A thousand documents cost six milliseconds of machine time; four hundred and thirty of them need a person to look; graph queries run at a p95 of 1.3 milliseconds.

Those map to budget, headcount and architecture constraint respectively. Chapter 17's report has a section called "definitions" that exists precisely to be where these three sentences come from.

## The measurement code

The chapter's only measurement code: 200 rounds × 400 records = 80,000 samples, timed per record.

<!-- code: cbg/ledger.py#validation_latency -->
```python
def validation_latency(records: list[dict], repeats: int = 200) -> dict:
    per_record: list[float] = []
    batch_times: list[float] = []
    for _ in range(repeats):
        started = time.perf_counter()
        for r in records:
            t0 = time.perf_counter()
            schema.check(r)
            per_record.append(time.perf_counter() - t0)
        batch_times.append(time.perf_counter() - started)
    best_batch = min(batch_times)
    stats = percentiles(per_record)
    stats["throughput_records_per_s"] = round(len(records) / best_batch, 1)
    stats["batch_best_ms"] = round(best_batch * 1000, 3)
    # Multiplication of a measurement, not a new measurement - labelled as derived.
    stats["per_1000_docs_ms"] = round(best_batch * 1000 / len(records) * 1000, 2)
    return stats
```

Two things to notice. **Throughput takes the best round** (the question is what this code costs, not what the machine was doing meanwhile), while **percentiles take every sample** (the question is what the distribution looks like). Those two choices are deliberately opposite: one removes noise, the other preserves it. A ledger that mixes them is incomparable — "p99 from the best round" and "p99 from all rounds" can differ by a factor of two.

## One sentence

**The ledger's job is not to prove the system is fast; it is to give "fast" a denominator.** Of the twelve rows here, machine time is 10⁻³ seconds, the review queue is 10² items, storage is 10⁶ bytes — three magnitudes, three different stages at which they bottleneck. And the 12× gap between p99 and max is the reminder: **the same code, at batch scope and at online scope, gives two answers**, and the ledger has to say which scope it is speaking in.

## Run it yourself

```bash
python3 -m cbg.ledger --out runs/15-ledger   # the thirteen lines, with their labels
```

The artefacts land in `runs/15-ledger/`: `metrics.json` (raw numbers) and `ledger.md` (the ledger). Your milliseconds will differ from this chapter's — **the line names, definitions and labels will not**, and that is the part that compares across machines.

## Exercises

**One, judgement.** Someone reports "validation is fast, p95 is 2.5 microseconds". Using this chapter's framework, what three questions do you need answered before you can decide whether that holds for your situation? (Hint: batch or online, how many per batch, how far the tail runs.)

**Two, hands-on.** Change `validation_latency`'s `repeats` from 200 to 1, rerun, and record how p50/p95/p99/max move. Then set it to 500 and rerun. Which numbers are stable and which wobble? If a ledger were run monthly with a different `repeats` each time, which line would break first?
