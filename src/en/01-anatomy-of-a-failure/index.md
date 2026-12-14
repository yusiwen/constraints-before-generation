<!-- status: draft -->

# Chapter 1　How a RAG System Breaks Without an Ontology

> **Thesis**: Three failure modes — one entity under three names, facts with no provenance, relations nobody can trace back — are not model-capability problems. They are missing contracts. The book's problem set starts here.
>
> **Deliverable**: A reproducible set of 30 bad samples that every later chapter measures against

## What this chapter is about

A RAG system has been in production for three months. Answers look right. Then someone asks whether СЕВЕРСТАЛЬ is on our list, and the system says no. The list does contain `PUBLIC JOINT STOCK COMPANY SEVERSTAL`. The knowledge base contains a Russian filing that says `Публичное акционерное общество "Северсталь"`. Nobody did anything wrong: the filing is verbatim, the list is verbatim, and retrieval matched exactly what it was given.

The model is not the problem. Run it ten more times, swap in something larger, write a sterner prompt — the answer is still no, because the thing that would make those two strings equal does not exist anywhere in the system. Not in a prompt, not in a Python file. It exists only in the naming habits of three different organisations.

This chapter splits that kind of failure into three positions you can work on separately, each with the real data, real output and real numbers this book uses. They are not three bugs. They are three missing contracts: identity, provenance, and relations. The nineteen chapters after this one each own a piece of them.

Both sources are public: GLEIF legal-entity registration (400 records, 100 each from China, Germany, the United Kingdom and Russia, CC0) and the US Treasury sanctions list (19,635 entries). Each side carries original-language names plus addresses and countries. They were chosen for a plain reason — few datasets make "one entity, several spellings" both citable and immediately concrete. The cost is stated up front: a quarter of the sample is Cyrillic, hard reading if you do not know the script, so every Cyrillic name below is paired with a Latin transliteration or its English alias.

## Collapse point one: one entity, three spellings

Three real records. The first is an entry on the sanctions list, the second an alias row attached to it, the third a GLEIF registration:

```text
Публичное акционерное общество "Северсталь"
PUBLIC JOINT STOCK COMPANY SEVERSTAL
PAO Severstal
```

All three are the same steel company. The first is the Russian legal name, the second the English alias the registry published, the third the short form used elsewhere. A human sees one entity. Every string comparison you can write sees three different things.

Of the 400 GLEIF records, 202 legal names contain non-ASCII characters — Chinese, Cyrillic, and German or French diacritics together. 118 records carry aliases, 240 rows in total, in four kinds: previous legal name, legal name in another language, trading name, abbreviated form. Matching those 240 rows against the sanctions list yields 12 cross-source pairs. **Eleven of the twelve connect only through an alias; exactly one is a literal legal-name hit.** The one is `AIRBRIDGECARGO AIRLINES LIMITED LIABILITY COMPANY`, spelled out in full on both sides — equal because it was written identically.

That 11-of-12 figure is the book's first number, and it says something inconvenient: nearly all of the matching power comes from the alias channel, and the alias is the field that least resembles a field. It is not a key and not an enum. Length varies, script varies, language varies, and the count varies from zero to four per record. Any system that models "company name" as one `varchar` is blind on exactly this channel.

The worse blindness is the quiet one. To compare names we normalise them: lowercase, strip the legal-form suffix, keep Latin letters and digits. Run that over the 400 records and **91 of them normalise to the empty string**. An empty string does not raise; it simply fails to match anything — and downstream, "no match" is indistinguishable from "no risk". 81 of the 91 can be rescued through an alias. The remaining 10 do not exist as far as the system is concerned.

One coincidence is worth remembering. This normaliser did not cause a disaster only because the sanctions side happens to contain zero empty strings (measured: 0). Had both sides produced them, 91 records would have matched the same single listing — a silent, system-wide false positive. That safety was luck, not design.

## Collapse point two: facts without a stated basis

The second failure is quieter: extraction succeeds, but what comes out cannot be interrogated.

Take one judgement. Every GLEIF record carries two similar-looking statuses: `registration.status` (issued or lapsed) and `conformityFlag` (conforming or not). 172 of the 400 have a lapsed registration; 182 are flagged non-conforming. Same thing? No — ten of the 182 are non-conforming while their registration is still valid. By jurisdiction the lapse rate is Russia 75/100, UK 44/100, China 33/100, Germany 20/100, a 3.75× spread.

Now a different field: `nextRenewalDate` against `lastUpdateDate`. In **168 of 400** records the renewal deadline precedes the last update. The reflex is to call that a data defect and add a temporal constraint to reject it. That reflex condemns 42% of legal records: those 168 mean "expired and not renewed", which is a fact, not a flaw.

Both examples say the same thing. **An extracted triple that carries a value but no basis cannot be interrogated later.** Whether a company "is compliant" depends on whether you mean registration status or corroboration flag. Whether a record "is broken" depends on whether you are hunting defects or reading business facts. If the record has a single `is_valid: bool`, that distinction dies at insert time and never comes back.

There is a third layer. 259 of the 400 are `FULLY_CORROBORATED` by a third party; 22 are `ENTITY_SUPPLIED_ONLY`. The two look identical in the table. When a downstream system receives "this company was registered in year X", it has no way to know whether that was verified or merely asserted. That is not a model failure — it is information the record never carried.

## Collapse point three: links you cannot re-check

The third failure matters most to this book, because the model may be right and you still cannot show it.

The 12 cross-source pairs land in storage as a relation: *entity A is probably entity B*. Ask why, and the best answer available is "name similarity 0.87". That answer cannot be checked. No line number, no character span, no statement of which field on which side entered the comparison, and no counterexamples — no list of pairs that looked similar and were judged different.

Compare a claim with provenance: `(file 3, page 17, paragraph 2, characters 118–147)`. Someone else can take it, open the file, jump to that offset, look, and agree or disagree. Similarity 0.87 offers nothing to jump to.

This is not fastidiousness. Sanctions matching feeds real decisions, and the moment someone asks for the basis, a claim without provenance has two fates: ignored as noise, or executed as fact. The first wastes the work. The second is worse.

## Why the three usual defences miss

Engineering usually answers with three layers. Each has a specific way of failing.

**Prompting.** Put "the same company may be spelled several ways" and "say so when unsure" in the system prompt. The problem is not that it never works; it is that it cannot be verified. The model complied this time, maybe not next time, and certainly not after a model swap. You cannot write a regression test for "complied this time", so you cannot know when compliance stopped.

**Fuzzy matching in retrieval.** Normalise, compute edit distance, add a synonym table. On Latin script this works well; on Cyrillic and Chinese it falls over — 11 of the 12 pairs cross a script boundary. And the threshold is one global knob: lower it and you recover a few more pairs along with two different Shenzhen supply-chain companies, while the report shows one number moving rather than which error moved.

**Post-processing after extraction.** Regexes and type checks to reject obviously wrong values. This catches malformed data and nothing semantic. The 168 renewal-date records are perfectly well formed and perfectly correct; they are facts. The thing that should be caught — which two entities this match claims, and on which field — is not in post-processing's field of view at all, because the data model never represented it.

What the three defences share: they all act on **values**. None acts on **relations**. Every failure in this book happens at the relation layer.

## One reproducible measurement

Enough abstraction. This section gives a minimal experiment you can run and recompute, and later chapters keep returning to the same apparatus.

The apparatus is small: 400 registration records, 19,635 sanctions entries, five constraints (type, cardinality, range, temporal, cross-field), and two arms — one with the constraints, one without. Then 40 faults are injected, each corresponding to a way real data breaks, split evenly across five kinds.

(Environment, data provenance and the numbers that prove you ran it: appendix F.)

```bash
python3 -m cbg.run --out runs/0-batch0
```

| arm | faults | silently admitted | refused | flagged |
|---|---|---|---|---|
| without constraints | 40 | **40** | 0 | 0 |
| with constraints | 40 | **0** | 24 | 16 |

The arm without constraints admits **all 40** faults silently. Be precise about what that means: not "without an ontology everything is wrong", but "without an ontology, wrong and right are indistinguishable in storage". That distinction decides what this book reports — a difference, never an accuracy figure.

In the constrained arm 24 are refused and 16 merely flagged. Why not all refusals: two of the five constraints can only flag, because their violations may be legitimate business facts — those 168 records again. "Blocked" comes in two kinds at different prices, and a flag nobody reads is a flag that did not happen.

On the real data the same apparatus reports a different set: 228 admitted, 172 flagged, 0 refused, silent-admission share 0.57. Cost 0.009 ms per record median, p95 0.019 ms — no model is called at this layer, so the cost is negligible; chapter 15 re-derives it.

The two sets must be reported separately. "Zero refusals on real data" alone suggests the constraint layer does nothing. "All 40 faults blocked" alone suggests production is being mass-rejected. Chapter 16 spends a whole chapter on this family of two-denominator errors.

## Thirty bad samples

These points are not offhand illustrations. They are collected as 30 reproducible bad samples, each with a one-line diagnosis, a reproduction command, and an assertion:

| class | n | meaning |
|---|---|---|
| real data defect | 7 | the data is like this; treating it as an error damages legal records |
| cross-source same name | 8 | one entity on both sides, spelled differently |
| level and alias confusion | 6 | parent/subsidiary, umbrella fund, rename, cross-language |
| our own bugs | 6 | normaliser, checksum, match cardinality — all happened this round |
| limits of constraint coverage | 3 | the constraint missed it, or fired by design rather than as a result |

Here is what one looks like. The sample "normalisation collapses 91 names to the empty string" is recorded in three parts: the diagnosis ("the textbook source of false negatives — dropping every non-Latin character does not report 'no match', it returns the empty string"), the evidence (the count in `scripts/case-stats.py`), and the assertion ("the number of records normalising to empty must equal 91, and must fall once Cyrillic is retained"). All three are needed. The diagnosis explains why it is a problem, the evidence lets anyone recompute it without trusting me, and the assertion tells me the day I break the code again. A diagnosis on its own is an opinion, not a sample.

`python3 scripts/build-bad-samples.py` rebuilds and re-asserts every sample; breaking one fails the run. Later chapters keep citing them: chapter 8 uses the eight cross-source pairs, chapter 12 the three coverage limits, and chapter 17 the six self-inflicted bugs — the hardest errors to admit are the ones you wrote yourself.

What matters here is not that normalisation is hard but that **the defect is a single character class**. The function quoted most often in this book is below: fifteen lines, six of them doing anything.

## Key implementation: the line that collapses 91 names to the empty string

What matters here is not that normalisation is hard but that **the defect is a single character class**. The function quoted most often in this book is below: fifteen lines, six of them doing anything.

<!-- code: cbg/lei.py#normalize_name -->
```python
def normalize_name(name: str) -> str:
    """Deliberately naive: NFKC, casefold, strip punctuation and legal suffixes.

    Naive on purpose. Chapter 8 shows this function is where level confusion
    starts: "Fidelity Advisor Series I - X Fund" and "Fidelity Advisor Leveraged
    Company Stock Fund" normalise to different strings although one is the
    umbrella and the other the sub-fund, while "ACME CO., LTD." and
    "Acme Co Ltd" normalise to the same string although they may be two
    different companies in two jurisdictions.
    """
    s = unicodedata.normalize("NFKC", name).casefold()
    s = s.replace("&", " and ")
    s = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", " ", s)
    s = re.sub(r"\b(co|company|corp|corporation|inc|incorporated|ltd|limited|llc|plc|gmbh|ag|sa|nv|bv|oy|ab|as|spa|srl|kk|pte|pty|holdings?)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()
```

The character class `[^0-9a-z\u4e00-\u9fff]+` is the whole error: it keeps Latin letters, digits and Chinese, and **replaces every Cyrillic character with a space**. So `Публичное акционерное общество "Северсталь"` is chopped into blanks, the last line strips the legal-form leftovers, and the result is the empty string.

Nowhere does it "decide to drop Cyrillic" — it simply fails to mention it. That is the signature of the class: no exception, no warning, a legal return value, and downstream it reads as "no match".

## Chapter summary

1. One entity with several spellings is normal registry practice, not a data defect: 202 of 400 names are non-ASCII, and 11 of 12 cross-source pairs connect only through an alias.
2. Normalisation manufactures false negatives silently: 91 names collapse to the empty string, and "no match" is indistinguishable from "no risk" downstream.
3. An extracted fact must carry its basis — which field, what level of verification, at what point in time — or a difference like 172 versus 182 disappears at insert time.
4. A link with no provenance can only be believed or ignored, never checked. That is a separate question from accuracy.
5. Five constraints take injected faults from 40 silently admitted to 0. That difference is the baseline for every experiment in this book.

## Exercises

**Judgement.** For those 168 records where the renewal deadline precedes the last update: if you decide they must be rejected, write down what happens to the business once rejection is live. If you decide they should be flagged, say what downstream must do for the flag to mean anything.

**Hands-on.** Change the normaliser in `cbg/lei.py` to keep Cyrillic characters, then rerun `python3 scripts/case-stats.py` and see how far the 91 empty strings drop. Write down your prediction first, then compare. The gap between prediction and result is the number of hidden assumptions in that function.
