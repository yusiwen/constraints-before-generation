<!-- status: draft -->

# Chapter 11　The Extraction Pipeline

> **Thesis**: Five steps from document to store: candidate triples, disambiguation, validation, commit, provenance. Every item carries a source span; what cannot be extracted is written unknown.
>
> **Deliverable**: A minimal five-step pipeline and its failure samples — and the reason the first step's failures have nothing to do with the model

## A pipeline is not "a model plus glue"

Treating extraction as a model call is the first misunderstanding in this class of system. The model does one step: it turns strings in a document into candidate values. Before it there is a format; after it there are validation, commit and provenance, and each of those steps has its own way of failing — and **most of the failures happen before the model runs**.

The five steps in this book:

1. **Candidate**: take "value plus where it sits in the document". The position is not metadata, it is identity — the same string appearing twice in one document is two candidates, and only position tells them apart.
2. **Disambiguation**: which entity does this value denote (chapter 8 is entirely about this step; the chapter keeps an interface only).
3. **Validation**: can this value hold (chapters 2, 3, 12).
4. **Commit**: write it, with which batch and which rule version it obeyed.
5. **Provenance**: when something goes wrong, answer "which line, which column".

A real example first. A team's report said "model extraction accuracy is only 72%". Digging in: the model's output was correct, and a piece of code before the write had concatenated one field into another, because the PDF-to-text conversion upstream had merged two table columns. The whole chain got attributed to the model, so they swapped in a bigger one, accuracy went to 73%, and then they swapped back. That misattribution is chapter 17's subject, and its root is usually at step 1: candidate boundaries were never recorded, so nobody could say whether the error happened in reading, splitting or writing.

There is no model client in this repository, so the extractor here is a rule-based stub. That is not dodging the hard part; it is measuring the **structural** losses on their own. What a model adds stacks on top of these numbers instead of replacing them.

## Measure the first step: the format decides half the loss

The same 400 records are rendered as documents in two formats, then read back by the same extractor. First, labelled and pipe-separated; second, plain comma CSV with no quoting — the format everyone writes first.

| Format | Record accuracy | Field accuracy | Wrong yet passing validation | Still passing without C3 |
|---|---|---|---|---|
| labelled (pipe) | 1.000 | 1.000 | 0 | 0 |
| bare comma CSV | 0.9775 | 0.9812 | 0 | **9** |

The labelled column is perfect because **no legal name in this slice contains a pipe** — a lucky coincidence, not a design principle. The comma column loses 9 records (45 fields), and the reason is concrete: 9 legal names contain a comma, `GE HANGWEI MEDICAL SYSTEMS CO., LTD.` gets cut in two, and every field after it shifts one place.

One real failure, field by field:

> `08J21IH6Q4W00ZCQXZ23`: the legal name `GE HANGWEI MEDICAL SYSTEMS CO., LTD.` reads as `GE HANGWEI MEDICAL SYSTEMS CO.`, jurisdiction goes from `CN` to ` LTD.`, entityStatus from `ACTIVE` to `CN`, and the renewal date from `2027-06-04T00:00:00Z` to `ISSUED`.

Five fields wrong, and not one of those 9 records was stopped by a constraint — because the shift only touches part of the row, and ` LTD.` happens to land in jurisdiction, which C3 validates against ISO 3166. **In other words, those 9 were caught by one constraint's luck.**

## One constraint wide

The last column of that table quantifies it: remove C3 (range) and the same 9 records pass **silently**. A pipeline that looks clean is one constraint wide.

That counterfactual is not rhetoric. It describes something very common in engineering: a system's "accuracy" is held up by one accidental check rather than by design. To tell which kind of system you have, remove that check and rerun — you get a zero or a non-zero, and those are different systems.

Is 2.25% a lot or a little? A cheap test: multiply the impact by the frequency. In these 9 records the truncated legal name makes downstream entity matching fail entirely (chapter 8: no matching name, no candidate), while jurisdiction corrupted to ` LTD.` throws 9 records into "unknown country" in any per-country report. The same wrong values cost an order of magnitude more in one use than the other — which is why a format problem should not be waved through as "low error rate" but judged by which field it lands in.

## Fix the format before discussing the model

Three reasons, each sufficient on its own.

**First, the format is the one fully controllable step.** If the model extracts badly, your options are another model, another prompt, more examples — none deterministic. If the format is wrong, you change one line of rendering code and it is fixed permanently.

**Second, format errors are inherited by the model, not the other way round.** If the upstream split is wrong, the strongest model still reads the wrong string; if the split is right, a weak model merely misses things instead of inventing them. In a report these look different: the first is systematic bias (one class of names is always wrong), the second is random omission.

**Third, you cannot measure the model until the structure is fixed.** With 2.25% structural loss, every model's ceiling is capped by that number; leave it in and the "model accuracy" you measure always contains the format's share. These 9 shifted records are a sample of exactly that mixture — nothing to do with the model, and it will be written onto the model's scorecard.

So the order is fixed: make the format lossless (this chapter), make provenance re-readable (this chapter), and only then discuss swapping models (chapter 16's three fake comparisons are entirely about the model not fixing a structural problem).

## Quoted CSV is the standard, with edges

Quoted CSV would rescue most of those 9. Its edges deserve definition: the standard escapes a quote inside a value by doubling it, so the parser must be a state machine, not "first quote to last quote" — the latter swallows the `""` in a value like `"A""B"`. This slice contains **94 legal names with a double quote**, and they all happen to be properly paired, which is why they cause no harm in the bare-comma format; on a feed with an unclosed quote the same parser starts eating characters.

That gives a cheap criterion for format choice: **count how many characters in your values collide with the separator.** Two minutes of counting, and the answer is usually "do not use a bare separator". This chapter's count is three lines: comma 9, double quote 94, pipe 0 — and that zero is this slice's luck, not a property of pipes.

## Spans: making an extracted value re-readable

The second step answers "where did this value come from". Not a file name — byte offsets. Every value carries the positions it was read from.

<!-- code: cbg/extraction.py#extract_labelled_spans -->
```python
def extract_labelled_spans(text: str) -> dict[str, tuple[str, int, int] | None]:
    """Same parse, but every value carries the offsets it came from.

    A span is a promise: re-reading the document at those offsets must return the
    value. That promise is what makes an extraction auditable - and it is checkable
    without a model, which is why the pipeline records spans from the first version
    rather than adding them later.
    """
    out: dict[str, tuple[str, int, int] | None] = {}
    for f in FIELDS:
        m = re.search(rf"{re.escape(FIELD_LABEL[f])}:\s*([^|]*)", text)
        if not m:
            out[f] = None
            continue
        raw = m.group(1)
        lead = len(raw) - len(raw.lstrip())
        start = m.start(1) + lead
        end = start + len(raw.strip())
        out[f] = (raw.strip(), start, end)
    return out
```

The value is in the docstring's claim: **a span is a promise — re-read the document at those offsets and you must get this value.** It can be checked without a model, which is why a pipeline should record spans from its first version rather than adding "provenance later".

Measured: 2400 values in the labelled format (400 records × 6 fields) re-read one by one, **2400 / 2400 hold**. The point of that number is that it can fail: an off-by-one space or a missed quote turns it into 2399 immediately.

The comma arm is less fortunate: after the shift, ` LTD.`'s span points at characters that genuinely exist in the document — **the span check passes and the value is wrong.** That is the sentence worth remembering from this chapter: a span proves the value came from the document; it does not prove the value went into the right field. Test those two separately.

Span storage has to be priced too, or "we'll add provenance later" sounds free. For the same 2400 values:

- value plus offsets: JSON 105,165 bytes, **1.32×** the document itself (79,422 bytes) — the values are duplicated;
- offsets only: 59,437 bytes, **0.75×** the document, about 25 bytes per value.

The conclusion is plain: store offsets only and re-read the value when needed. Provenance then costs three quarters of the document size instead of an extra copy — and the re-read is itself the check (that 2400/2400), so one step does two jobs.

## unknown is not the empty string

The third decision: what to emit when nothing could be extracted.

The empty string is a legal value and downstream will believe it; `unknown` is not a value but a statement — "something belongs here and I did not get it". The two look similar in storage and are entirely different in meaning: the first reads as "the name is empty", the second as "to be filled".

In this chapter's six fields, the 400 records have **no empty values at all**, so the unknown path is never exercised on real data — it is exercised by the samples in `bad_samples/`, whose assertions check that the output is `unknown` rather than `""`. A branch exercised only by bad samples is the third kind of gap this book accepts (the other two are in appendix D and chapter 17).

The five steps pass records shaped like this, one candidate per line:

```
{"field": "legalName", "value": "GE HANGWEI MEDICAL SYSTEMS CO., LTD.", "span": [1234, 1272], "doc": "gleif:08J21IH6Q4W00ZCQXZ23", "batch": "2026-12-12"}
```

Four elements: field name, value, position, document and batch. It looks plain, and every element answers a question asked later — the field name decides which constraint validates it, the position decides whether it can be re-read, the batch decides which generation of data this number belongs to. Drop `batch` and in a year you cannot answer which rule version accepted the record; drop `span` and you cannot answer whether the value was in the original at all.

## Where each of the five steps fails

| Step | What failure looks like | Who can see it | Measured in |
|---|---|---|---|
| candidate | value cut wrong, position wrong | span re-read | this chapter (2400/2400; 9 shifted) |
| disambiguation | two entities taken as one | a ground-truth set | chapter 8 (239 positives) |
| validation | a bad value gets through | a constraint | chapter 12 (16-cell matrix) |
| commit | written, but no batch recorded | the manifest | appendix D (sha256) |
| provenance | a conclusion cannot be traced | a human audit | chapter 17 (three readers) |

Use this table when debugging, row by row, instead of guessing "is the model any good". **Three of the four rows have nothing to do with the model**, and that ratio is the chapter's claim.

## It gives chapter 17's fourth metric a denominator

Chapter 17 has four metrics, and extraction accuracy has been blank because this chapter did not exist. It can be filled now, but only precisely:

- structural loss: **9/400 = 2.25%** (caused by format choice; any model inherits it);
- model loss: **not measured** (no model client in this repository);
- the two multiply rather than add: a 98% model on a 97.75% structure is 95.8%, not 99.75%.

The conditions for closing the model gap are worth stating so nobody thinks it is a single run: a pinned model version (otherwise the number changes per deploy), a human-labelled truth set (mechanical ground truth validates aliases, not extraction), and the structural loss held fixed (otherwise model and format losses are inseparable). Miss one and the number cannot go into a report.

So even with this number filled in, chapter 17 must still say "model loss not measured". Half a number is better than none, but half a number without saying which half is worse than none.

## One sentence

**The pipeline's first step is not the model, it is the paper.** How the paper separates fields and escapes quotes decides what you can read losslessly; whether you record positions decides whether you can prove you read the original; whether you emit unknown decides whether you can tell "absent" from "not extracted". All three happen before the model, all three are in your code, and all three are recomputable from this chapter's command.

## Run it yourself

```bash
python3 -m cbg.extraction --out runs/11-extraction   # both formats, spans, missing values
```

The artefacts land in `runs/11-extraction/` as `metrics.json` and `report.md`: the table above, the field-by-field differences of the 9 shifted records, and the span verification rate.

## Exercises

**One, judgement.** Your pipeline parses quoted CSV, so commas inside names are escaped correctly. One value now contains a double-quote character itself. The standard escapes it by doubling the quote; if your parser implements "first quote to last quote", what breaks? Estimate the blast radius using this chapter's 94 names containing quotes.

**Two, hands-on.** Add `legalForm` to `FIELDS` (it contains nulls in this data) and rerun `python3 -m cbg.extraction`. Answer: how many empty values are there, does the stub emit `""` or `unknown` for a null, and what is the smallest change that makes it emit unknown?
