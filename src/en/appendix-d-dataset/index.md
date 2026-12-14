<!-- status: draft -->

# Appendix D　The Running Case Dataset and Its Licence

> **Thesis**: What the book's two data sources are, which rows were sampled, which fields were dropped, how many known defects there are, and what falls outside both licences. Where a licence is ambiguous, say so — an ambiguous licence is more dangerous than a missing one.
>
> **Deliverable**: A data sheet an auditor can check line by line, plus three recomputable verification commands

## Two sources, and why they can be joined at all

**GLEIF** is the Global Legal Entity Identifier Foundation: a non-profit founded in Basel in 2014 under the aegis of the Financial Stability Board. It operates the **LEI** (Legal Entity Identifier), a 20-character alphanumeric code defined by ISO 17442, one per legal entity. The data is published through a public Access Service that needs no authentication, at `https://api.gleif.org/api/v1/lei-records`; every response carries `meta.goldenCopy.publishDate`, which is the only reliable answer to "which batch am I holding?". At sampling time it was **2026-12-12**. Queried again while writing this appendix, the registry held **3,526,588** records with the golden copy at 2026-12-13.

**OFAC** is the U.S. Treasury's Office of Foreign Assets Control, and its **SDN** list (Specially Designated Nationals) is the base list behind sanctions screening. It ships as three CSV exports, and the case uses all three:

| File | Content | What the book uses it for |
|---|---|---|
| `SDN.CSV` | entNum, name, type, sanctions programme | names and entry numbers on the listing side |
| `ADD.CSV` | entNum, address lines, country | makes a cross-source pair **decidable at all** |
| `ALT.CSV` | entNum, alias number, alias type, alias | the mechanical ground truth in chapter 8 |

The address column is not decoration. Chapter 8 started without `ADD.CSV`, and most of the 60 cross-source pairs turned out to be undecidable: with names alone, two people guessing produce two guesses. With addresses and countries, about half the pairs became answerable. **That is this book's first lesson in losing information for the sake of symmetry and thereby destroying a whole round of work.**

There is exactly one reason these two sources can be joined: both are public, both carry original-language names, and anyone can rerun them. **They share no identifier.** OFAC entries have no LEI and no registration number; GLEIF has no sanctions field and no entNum. So every cross-source conclusion can only be "the same entity on the available evidence", never "this is the same entity".

## Sampling: one hundred per jurisdiction, four jurisdictions

The GLEIF side is fixed in `scripts/fetch-case.py`: `entity.status=ACTIVE`, `entity.legalAddress.country` in **CN / DE / GB / RU**, page size 100, page 1, sorted ascending by `lei`.

Those four were not chosen to cover the world. They were chosen to cover four different failure mechanisms:

- **CN**: long legal forms (有限公司, 股份有限公司), and characters that no ASCII normaliser touches;
- **DE**: `GmbH`, `AG`, `UG (haftungsbeschränkt)` suffixes, with a good share of names that are also ordinary English words;
- **GB**: funds and holdings, where an umbrella and its sub-funds share a prefix — the natural habitat of level confusion;
- **RU**: Cyrillic, where any normaliser that keeps only Latin characters fails completely.

One recomputable detail, and the easiest mistake in any per-country aggregate: **sampling by legal-address country is not sampling by jurisdiction.** Across these 400 records the actual `jurisdiction` distribution is CN 99 + HK 1, GB 99 + GB-SCT 1, RU 99 + UN 1, DE 100. One legal entity can be registered in one country and established in another. Before grouping by country you have to decide whether you mean `legalAddress.country` or `jurisdiction`; the two give different numbers.

Nothing was randomised. The sort, the page number and the filters are fixed, so anyone rerunning this batch gets the same 400 records — until the golden copy moves.

## Files and fingerprints

| File | Rows | Size | sha256 (first 12) |
|---|---|---|---|
| `lei.jsonl` | 400 | 0.37 MB | `34df1255b9f1` |
| `sdn.jsonl` | 19,635 | 4.48 MB | `c491738b8263` |
| `alt.csv` | 20,233 | 1.07 MB | `3403eb8de4b8` |

`manifest.json` records the golden-copy date, the fetch time (`fetchedAt` 2026-12-12T11:56:30Z), both source URLs and licences, the list of dropped fields, the list of known defects, and a sha256 per file. Three commands cover the whole check:

```bash
python3 scripts/fetch-case.py --check    # every file against its manifest sha256
python3 scripts/case-stats.py            # every number this book quotes from the data
python3 scripts/fetch-case.py --alt-only # refresh ALT.CSV only; the sample stays put
```

The second command prints the numbers behind every table in the book. The third refreshes only the alias file and leaves the 400-record sample alone — refetching GLEIF would move the sample under the chapters' feet, which is why it is a separate switch rather than part of a full fetch.

One easily missed engineering detail: `alt.csv` is CRLF, and its sha256 is recorded in the manifest, so `.gitattributes` marks `data/case/*` as `-text`. On the first commit git normalised the line endings — `3403eb…` in the working tree, `d74e17…` in the repository — and **every fresh clone would have failed `--check`**. The hash is the check, so the bytes have to survive git.

## What was kept, what was dropped

The GLEIF side keeps 20 fields: `lei`, `legalName`, `legalNameLang`, `otherNames[]` (with `name`/`type`/`lang`), `legalAddress`, `headquartersAddress`, `jurisdiction`, `category`, `legalForm`, `registeredAs`, `entityStatus`, `creationDate`, `initialRegistrationDate`, `lastUpdateDate`, `nextRenewalDate`, `registrationStatus`, `corroborationLevel`, `conformityFlag`.

Dropped: the BIC/MIC/OCID/QCC/GEM/permid/openSupplyHub/spglobal cross-reference ids, `transliteratedOtherNames`, `otherAddresses`, `eventGroups`, `successorEntity`.

Dropped on the OFAC side: the vessel columns, `remarks`, date of birth, and title. **Date of birth and title need a sentence of their own**: `sdn.jsonl` does contain **7,583 individual records** (plus 1,564 vessels, 342 aircraft, and 10,146 entries typed `-0-`). The book uses their name field exactly as it uses every other name — for cross-source candidates — and reads, displays and stores no personal identifier at all. A public list is public; public is not the same as worth copying into a book.

All of these were dropped for one reason: every chapter needs names, aliases, addresses, countries, status and dates, and nothing else. The fewer the fields, the easier it is to check the correspondence between the tables in this appendix and the files on disk.

## Known defects

Eight, each recomputable.

1. **No bridging key.** OFAC has no LEI and no registration number; GLEIF has no sanctions field. Cross-source matching rests on names, countries and address lines.
2. **91 names normalise to the empty string.** Of the 400 records, 91 collapse; 81 are recoverable through an alias, 10 are not.
3. **202 legal names contain non-ASCII characters.** This is why an ASCII-only normaliser is a catastrophe on this data.
4. **Ten records whose status fields disagree.** 172 records have `registrationStatus` LAPSED; 182 have `conformityFlag` NON_CONFORMING. The second set contains the first, and the extra 10 are "not lapsed and not conforming". Chapter 12's table shows that the cross-field constraint catching 172 records adds no information, precisely because the other field already says 182.
5. **168 records with a renewal date in the past relative to the last update.** `nextRenewalDate` earlier than `lastUpdateDate` is not dirty data: the renewal date follows the registration anniversary while the update date fires whenever something changes, so they can legitimately invert. Chapter 19 uses this as its second antipattern: written as an error-level constraint, "renewal must follow update" refuses 168 legal records.
6. **Aliases cover 118 records (240 rows) but only 12 cross-source matches.** Eleven come via alias, one via legal name. An alias is not a general solution; it covers only what the registry itself has declared.
7. **3,223 OFAC entries have no country.** 16,412 of 19,635 carry a country and 16,415 carry an address. An entry without a country is *undecided* in a cross-source pair, not *different*.
8. **The type distribution is badly skewed.** `-0-` 10,146, individual 7,583, vessel 1,564, aircraft 342. Anyone hoping to run a legal-entity-versus-person experiment on this list has to accept first that more than half the entries carry no type information at all.

## Licence: three sources, three sets of terms

**GLEIF: CC0 1.0.** The terms of use, §II.3, verbatim: *"The data available through the Access Service are provided under the CC0 licence"* (https://www.gleif.org/en/meta/lei-data-terms-of-use). CC0 waives copyright and related rights: commercial use, redistribution, no attribution required. The book still names the source, not because the licence demands it but because recomputation does — the reader has to know which batch to fetch.

One clause is worth honouring anyway: **do not imply GLEIF endorsement.** So the book says "LEI data, CC0, from GLEIF" and never "GLEIF-certified".

**OFAC: a work of the U.S. government.** Under 17 U.S.C. §105, works prepared by U.S. government employees in the course of their duties are not subject to domestic copyright, and this list is treated as public domain on that basis. That is the common reading, not legal advice from this book — in a regulated setting, ask your own counsel.

**The book's own two halves**: code Apache-2.0 (`LICENSE`), prose CC BY-NC-SA 4.0 (`LICENSE-BOOK.md`).

**What about the derived files?** `lei.jsonl`, `sdn.jsonl` and `alt.csv` are derived from CC0 and public-domain material and ship with the repository under no additional restriction — adding one would work against the point of CC0. Be precise about the boundary, though: the prose's CC BY-NC-SA 4.0 does **not** cover these three files. Take them and use them commercially if you like.

## What this data cannot prove

Chapter 4's card requires a test that can fail. It deserves an equally important limit alongside: **being able to fail does not mean being able to generalise.**

- **The candidate pool is not a top-k.** The 300 negatives in chapter 8 were constructed by rule (150 of them share at least one token), not drawn as a random top-k from a retrieval run. Its precision cannot be read as "of the top 100 production hits, this many are right".
- **The sample is not random.** One hundred per jurisdiction covers four failure mechanisms; it does not estimate a population.
- **The one-in-four Russian share was chosen.** In real Chinese, German and British business data the share of Cyrillic names is close to zero. The sample amplifies it because this book has to show that cross-script normalisation fails silently — and that needs to be in plain view.
- **The 12 cross-source matches are not ground truth.** They are "the same entity on the available evidence", and appendix D stops there. The 239 positives chapter 8 builds from registry-declared aliases are what precision and recall can be computed on.

## What refetching will give you

`python3 scripts/fetch-case.py` with no arguments refetches all three files and rewrites the manifest. Think before doing it: **every number in the chapters stops being true.** Chapter 1's 202, 91 and 11-of-12; chapter 8's three-arm table; chapter 12's 16-cell matrix; chapter 16's 40/0/24/16; chapter 19's five antipatterns — all of them rest on the 2026-12-12 batch.

Three legitimate uses: `--check` to verify the batch you hold; `--alt-only` to refresh just the aliases; a full fetch treated as a new experiment, with every number recomputed and every chapter rewritten. The third has not been done here, so the book does not claim "you will get the same results" — only "you will get results on the same path".
