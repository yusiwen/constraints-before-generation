<!-- status: draft -->

# Chapter 8　Entity Resolution and Alignment

> **Thesis**: The hard part is not similarity scoring but level confusion: treating department and position as the same layer breaks every downstream constraint.
>
> **Deliverable**: An alignment evaluation set and the failure samples caused by level confusion

## What this chapter is about

Entity resolution looks like similarity scoring in the textbook: normalise both names, compute edit distance or Jaccard, and call anything above a threshold the same thing. The route works, produces a number, and ships — and then it fails quietly, in ways a dashboard will not show: a parent and a subsidiary become one company, a rename becomes two, two levels of one fund become one.

This chapter argues that **similarity is not the hard part; level is.** Department and position live on different layers, and forcing a similarity score onto them yields a clean, meaningless number. Company, fund and agency names carry the same structure: umbrella fund and sub-fund, group and subsidiary, old name and new name, Chinese registration and English registration. Whether such a relation holds is decided by the registry, not by the string.

The argument runs in two steps. First measure what similarity can reach, using ground truth the registry itself states. Then show what it cannot reach: level.

## The apparatus: ground truth nobody has to judge

Start with where the truth comes from, because it decides how much any number in this chapter is worth.

GLEIF states which names denote the same entity: `PREVIOUS_LEGAL_NAME`, `ALTERNATIVE_LANGUAGE_LEGAL_NAME`, `TRADING_OR_OPERATING_NAME`. Those statements are ground truth; neither I nor you have to judge them. The 400 records carry 240 such alias rows; dropping the ones byte-identical to the legal name leaves **239 positive pairs** — 93 trading names, 99 cross-language legal names, 47 previous legal names. By script: 195 Cyrillic, 26 Latin, 18 Chinese.

Negatives come from "different registration number and different LEI", which in this slice means different entities: 300 pairs, **150 of them sharing at least one token**. Hard negatives are not optional — build a negative set from names that obviously differ and every matcher scores perfectly.

(Environment and expected numbers: appendix F.)

```bash
python3 -m cbg.entity_eval --out runs/8-entity-resolution
```

## Three generations of normalisation, each forced by the last one's bug

Chapter 1 reported that the "lowercase, strip legal forms, keep Latin" normaliser collapses 91 of the 400 names to the empty string. Here that defect gets a price.

| rule | precision | recall | false-positive rate | Latin recall | Cyrillic recall | Chinese recall |
|---|---|---|---|---|---|---|
| `exact` (v1, Cyrillic dropped) | 0.465 | **0.385** | **0.353** | 0.077 | 0.462 | 0.000 |
| `exact` (v2, scripts kept) | 1.000 | 0.113 | 0.000 | 0.077 | 0.128 | 0.000 |
| `jaccard ≥ 0.5` (v2) | 0.882 | 0.280 | 0.030 | 0.423 | 0.287 | 0.000 |
| `jaccard ≥ 0.5` (v3, strip before folding) | **1.000** | **0.305** | **0.000** | 0.423 | 0.318 | 0.000 |

The first row is the hardest to own: **v1 has the best recall because it is wrong most inventively.** 91 names collapse to the empty string, empty equals empty, and a large part of the 239 positives get called matches. Precision falls to 0.465, the false-positive rate reaches 0.353. Judge by recall alone and v1 wins.

The second row is what remains once empty strings are gone: perfect precision, recall down to 0.113. That is not a regression; it is the honest level — literal equality recovers a tenth of the aliases the registry itself published.

Rows three and four differ in threshold and in operation order. Dropping to a 0.5 Jaccard lifts recall to 0.280 for a 3% false-positive rate. The false positives are worth reading in the original:

```text
МЕЖДУНАРОДНАЯ КОМПАНИЯ С ОГРАНИЧЕННОЙ ОТВЕТСТВЕННОСТЬЮ «АДОРАБЕЛЛА»
Общество с ограниченной ответственностью "ПродМир"
```

Two unrelated Russian companies, called the same by a 0.5 Jaccard. The threshold is not the cause. The cause is an ordering bug inside the normaliser: v2 folds accents (NFKD) first, and NFKD decomposes the Cyrillic `й` into `и` plus a combining mark, so `ограниченной` becomes `ограниченнои` — while the legal-form pattern was written with `й` and stops matching. "Limited liability company" survives as two ordinary tokens, and every Russian LLC shares them.

v3 strips legal forms before folding. Every shell-token false positive disappears, and recall *rises*, 0.280 to 0.305. Same data, same rules, two operations swapped.

Put the three generations side by side and the chapter's first lesson is on the table: **normalisation is not preprocessing, it is decision logic.** Every dropped character, every stripped suffix, every reordered step changes who equals whom — and its failures are invisible in the output, because the empty string and "no match" look identical in a log.

## The wall: cross-script is irreducible

After the fix, recall is 0.305. Of what remains, the largest block is unreachable by construction: 99 positives are `ALTERNATIVE_LANGUAGE_LEGAL_NAME`, meaning **the same entity registered under a name in another language**. A string rule cannot cross that, because the two sides share no tokens.

Two real pairs:

```text
百思德投资有限责任公司  ↔  100 SIDE INVESTMENT LIMITED LIABILITY COMPANY
摩根全球新兴市场混合型证券投资基金(QDII)  ↔  JPMorgan Global Emerging Markets Hybrid Fund (QDII)
```

In the first, 百思德 is rendered as `100 SIDE` (百 = 100, 思德 = side) — not a transliteration but somebody's literal re-invention of an English name. In the second, 摩根 becomes `JPMorgan`, and the same record also carries `CIFM GLOBAL EMERGING MARKETS FUND` as a previous name. Word-overlap rules score zero on both.

Split the positives by alias type and the source of the wall is explicit (best rule, `jaccard ≥ 0.5` on v3):

| alias type | recovered | recall |
|---|---|---|
| trading name | 56 / 93 | 0.602 |
| previous legal name | 17 / 47 | 0.362 |
| cross-language legal name | 0 / 99 | **0.000** |

Per-script recall says the same thing: Latin 0.423, Cyrillic 0.318, Chinese **0.000** — 18 pairs, not one recovered. The Chinese column is not a threshold problem; no threshold moves it, because a Chinese legal name and its English alias have no lexical intersection at all.

So the ceiling on this route is not the algorithm, it is **script**. Crossing it requires translation or transliteration: either a human supplies the mapping or a model proposes candidates, and a model's proposals have to be validated, since "looks alike" is precisely what models do best and trust least. The destination is not the matcher but the alias structure in the ontology — store "this is the same entity's name in another language" as a typed assertion instead of re-guessing it on every run.

## Similarity cannot compute level

Now the chapter's real subject. The failures above share a shape: they miss. The ones below are worse, because **they match, and match wrongly**.

Four real samples, all from these 400 records.

**Looks like a hierarchy, registry says rename.** `Fidelity Sterling Corporate Bond Fund` and `Fidelity Institutional Funds - Sterling Corporate Bond Fund` are highly similar strings. The old name embeds `Institutional Funds` — the shape of an umbrella fund — so "parent fund and sub-fund" looks obvious. The registry's relation is `PREVIOUS_LEGAL_NAME`: one fund changed its name. Here similarity does not miss; it **reads a rename as a level**, which is the wrong direction. That failure is more dangerous than a miss, because it produces a conclusion that sounds professionally informed.

**Before and after a rename.** `TAYSIDE PENSION FUND` carries `TAYSIDE SUPERANNUATION FUND` as its `PREVIOUS_LEGAL_NAME`. High similarity, relation is "same entity, different time". With a single `name` field, records in historical documents that use the old name and records that use the new one become two companies — or one company with the time dimension silently gone. Both are wrong.

**Cross-language legal names.** The Morgan pair above: Chinese and English are two registrations of one entity. Similarity cannot express it, because these are not similar entities; they are the same entity. The correct representation is "same entity plus a language tag", not a score.

**Legal-form variants.** `BCS Holding, Limited Liability Company` and `BCS Holding, LLC` are two spellings of one legal form. Normalisation has to erase the difference to match them, while the legal form must survive as an attribute — otherwise "is this company a limited liability one" becomes unanswerable. **One field that must be ignored for comparison and preserved for conclusions** is something a similarity model cannot hold.

The reverse case is just as fatal: two companies with the same name in different jurisdictions normalise to identical strings, similarity 1.0. No threshold stops that false positive, because at the string level they really are identical. Only jurisdiction and registration number separate them — level information again.

Four positives and one counterexample, all pointing the same way: **what decides these relations is the registry, not the string.** Fund structure defines umbrella-versus-sub; a time interval defines old-versus-new; a language tag defines the cross-language case; a registration number defines the jurisdiction split. The string matters only at the last step — confirming that two strings might be related at all.

## How to build it

Turning matching into one score is the cheapest design and the one that fails. The workable structure separates **candidate generation** from **decision**:

1. **Identifiers first.** A shared identifier (LEI, registration number, BIC, tax ID) means no similarity is computed; it is the same entity. In this round it resolves nothing, because none of the 12 cross-source pairs shares an identifier — OFAC has no LEI and no registration number. It stays first because it is the first gate wherever identifiers exist, and you do not delete a gate because your current data lacks the key.
2. **Structure second.** Jurisdiction plus registration number plus address agreeing is enough to call a pair the same, or highly likely, even with different spellings. Chapter 1 established that the two sources share no identifier, so this step only partly applies cross-source.
3. **Typed aliases.** Store previous names, other-language names and trading names separately, each with its time interval and language. Only after this do the four level samples become answerable: asked whether two records are the same, the answer is "yes, and it is a rename", not "similarity 0.91".
4. **Similarity generates candidates only.** Use it to cut 19,635 listings down to 20 candidates; let the first three steps decide. Letting similarity decide is letting "looks like" stand in for "is".

The ordering is not style. Move step four to the front and you have the system from the opening of this chapter: it runs, it scores, it ships, and then it fails quietly on renames and fund structures.

## This evaluation set, and its boundary

The correct name for this evaluation set is **alias resolution**, not cross-source alignment. The difference matters, because a number quoted outside its boundary becomes a lie nobody had to tell.

- What it measures: given "the registry says these two names denote one entity", can the matcher recover the pair?
- What it does not measure: given two records that share no identifier and differ in name, can anything decide whether they are one entity?

That second half **has no mechanically available ground truth on this data**: OFAC has no LEI and no registration number, so a cross-source pair has no determinate answer. I tried to fill the gap with human annotation — 60 candidate pairs, a single-axis label, a two-rater kappa threshold — and the annotator (me) did not know the domain and could not read Russian, so the round was not run; the tooling and codebook stay in the repo for someone who has the domain or the language. That episode is part of this chapter's conclusion: **the cost of cross-source ground truth is mostly not labelling, it is finding someone who can judge.**

So the numbers here may only be quoted like this: "on 239 same-source alias pairs stated by the registry, the best string rule reaches precision 1.000, recall 0.305, and Chinese recall 0.000." Not "entity resolution accuracy is 30%", and certainly not "cross-source alignment accuracy is 30%".

In chapter 8's table, v2 and v3 differ by a false-positive rate of 0.030 against 0.000. That difference comes from the order of two statements in the 23 lines below, not from any change of algorithm.

## Key implementation: v3 is two operations in a different order

In chapter 8's table, v2 and v3 differ by a false-positive rate of 0.030 against 0.000. That difference comes from the order of two statements in the 23 lines below, not from any change of algorithm.

<!-- code: cbg/lei.py#normalize_v3 -->
```python
def normalize_v3(name: str) -> str:
    """Third generation: strip legal forms BEFORE folding accents.

    v2 folds first, and folding is lossy for the very patterns it needs to match:
    NFKD turns Cyrillic й into и + a combining breve, so "ограниченной" becomes
    "ограниченнои" and no longer matches the legal-form pattern, which was written
    with й. The suffix survives as ordinary tokens, and two unrelated Russian LLCs
    then share "ограниченнои" and "с" - enough for a 0.5 Jaccard threshold to call
    them the same company.

    Order here is: casefold, strip legal forms on the unfolded string, then fold,
    then strip punctuation. The measurement in runs/8-entity-resolution keeps v1, v2
    and v3 side by side, because the difference between v2 and v3 is exactly the
    false-positive rate and nothing else.
    """
    s = name.casefold().replace("&", " and ")
    s = re.sub(LEGAL_FORMS, " ", s)
    s = re.sub(CYR_FORMS, " ", s)
    s = re.sub(CN_FORMS, " ", s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^0-9a-z\u00c0-\u024f\u0400-\u04ff\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()
```

Look at where `re.sub(CYR_FORMS, ...)` sits relative to `unicodedata.normalize("NFKD", ...)` above it: strip legal forms first, fold accents second. v2 had them reversed, and NFKD decomposes `й` into `и` plus a combining mark, so a pattern spelled with `й` stops matching, the shell survives as tokens, and two unrelated Russian LLCs share `ограниченнои` and `с`.

What deserves a second read is how little this code does: no similarity, no threshold, no dictionary. Its entire job is defining what counts as the same string — and both failure directions in chapter 8 live inside that definition.

## Chapter summary

1. Similarity reaches less far than it looks: of 239 registry-stated alias pairs, the best string rule recovers 0.305, and 0.000 of the Chinese ones.
2. Normalisation is decision logic: v1's Cyrillic dropping produced a 0.353 false-positive rate, v2's folding order turned legal-form shells into shared tokens, v3's reordering cleared the false positives and raised recall.
3. Cross-script is irreducible: 99 positives are, by definition, one entity written in two languages, and no lexical rule enters that gap.
4. Level confusion is the real difficulty: umbrella versus sub-fund, old name versus new, cross-language, legal-form variants — similarity either decides wrongly or cannot state the relation; same name in different jurisdictions is a false positive no threshold removes.
5. The build order is identifiers, structure, typed aliases, and similarity as a candidate generator only.

## Exercises

**Judgement.** Calling `Fidelity Sterling Corporate Bond Fund` and `Fidelity Institutional Funds - Sterling Corporate Bond Fund` the same entity has three concrete consequences. Write one down and say how it would show up in a report — phrased as something observable, not as "might be inaccurate".

**Hands-on.** Split the positive set in `cbg/entity_eval.py` by alias type, then run the rules against each part separately. Recall on the 93 trading names comes out clearly above recall on the 99 cross-language names. Write both numbers down, then answer: what does a single aggregate recall hide?
