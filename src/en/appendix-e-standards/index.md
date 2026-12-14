<!-- status: draft -->

# Appendix E　Standards and Tools

> **Thesis**: What RDF, OWL 2, SHACL, SKOS and SPARQL each govern, plus a minimal toolchain. No syntax encyclopaedia.
>
> **Deliverable**: A capability-boundary table and a register generated from the book and checked in both directions — with verified rows separated from merely cited ones

## One table for "who governs what"

The five names get mixed into a single blob called "the semantic stack". Their boundaries are actually sharp:

| Standard | Governs | Does not govern | Where this book uses it |
|---|---|---|---|
| **RDF 1.1 / Turtle** | writing subject–predicate–object as text | constraints, validation | appendix B's shape and OWL sketch |
| **OWL 2** | classes, properties, cardinality, entailment | **no cross-property comparison**, no checksums | appendix B's negative case |
| **SHACL** | validating a shape against an RDF graph | comparison must be delegated to SPARQL | appendix B's delegation arm |
| **SKOS** | vocabularies: broader/narrower/related | no data validation | terminology work (unused here) |
| **SPARQL 1.1** | querying and comparison | no ingest-time blocking | appendices B and E, chapter 9 |

In one line: **RDF governs shape, OWL governs entailment, SHACL governs validation, SKOS governs vocabulary, SPARQL governs queries.** All five can "express knowledge"; only SHACL and SPARQL can complain when the data is wrong — and that is this book's selection criterion: **prefer the one that can complain.**

## The minimal toolchain

This book deliberately uses only the standard library, but a real project's minimal stack looks like this, ordered by how avoidable each layer is:

| Layer | Minimal choice | Can it be skipped |
|---|---|---|
| identifier validation | twenty lines of hand-written code (chapter 2's C1) | **no**: the only place a checksum can be computed |
| structural validation | JSON Schema or Pydantic | pick one; cross-field comparison goes to the host language |
| graph validation | SHACL (for RDF) or Cypher (for a graph) | yes: chapter 9's four rows show this data has not reached the point where a graph pays |
| vocabulary | SKOS, or a two-column table | yes: appendix A is the latter |
| query | indexed joins (relational) or a graph engine | yes: same reason |

The "can it be skipped" column is the book's position: **what can be skipped is the expression layer; what cannot is the execution layer.** A project with Pydantic plus two hand-written checks usually constrains more than one that installed a semantic stack nobody runs.

## The register is generated from the book

A printed list of standards does not go wrong so much as go stale: the text changes, cites something new, and the appendix never hears about it. So this appendix's register is scanned out of `src/` and checked in **both directions**:

```text
registered but unused in the text: 0
planted on purpose (OpenAPI 3.1, used nowhere) -> caught 1 entry
used in the text but not registered: 0
```

The first and third lines are this repository's current result; the second is the **deliberately broken** run that proves the check is not empty — a check nobody has watched fail equals no check, a lesson this book's gate has already paid for once.

Why the first check exists deserves spelling out: "registered but unused" means the appendix is **borrowing a standard's reputation**. A reader who sees "this book uses SHACL" assumes there is working experience behind it; if the text never mentions it, that is mislabelling.

## Links: a snapshot, not a live fetch

URLs in the text are extracted and compared against a committed snapshot:

```text
snapshot standards/links.json covers 2; this run: 2 with status 200, 0 failed, 0 unrecorded
```

Why a snapshot rather than fetching every time: **a gate must not go red because somebody else's site hiccuped.** A DNS wobble should not fail a book build, but a dead link must be noticed — so the snapshot records when each was checked and what came back, and `--refresh` is the only path that touches the network.

The reasoning matches appendix D's pinned batch: **either pin one copy or recompute the baseline every time; never use fresh data without recording it.**

## Verified versus merely cited

This is the table most worth copying out of the appendix. Of ten register entries, exactly two are **verified**:

| Entry | How far it was checked |
|---|---|
| GLEIF API | actually called (400 records, two pages), terms actually read and the data committed on that basis |
| OFAC SDN/ALT | actually downloaded and parsed (19,635 entries + 240 alias rows), confirmed as a US government work |

The other eight (ISO 17442, JSON Schema 2020-12, SHACL, OWL 2/SWRL, SPARQL 1.1, Cypher, RDF/Turtle, Pydantic v2) are labelled **`cited only`**: the book uses them for comparison but **never verified clause numbers or version behaviour**. Three specific things not done:

1. **ISO 17442 clause numbers**: the book says "two check digits" and never cites a clause;
2. **The full JSON Schema 2020-12 keyword set**: the book proves only that no cross-field comparison keyword exists, not the whole table;
3. **Pydantic v2 API details**: `model_validator(mode="after")` appears in appendix B, but that code is **not run here** (zero dependencies), so its correctness is cited, not exercised.

Writing those three out is worth more than labelling all ten "verified". **A reader needs distinguishability, not completeness.**

## The capability-boundary table: three columns for the selection meeting

At the actual meeting, both tables above are too long. Three columns suffice:

| Question | If yes, choose |
|---|---|
| Does it need anything beyond a regex or a checksum? | yes → host language (Pydantic or hand-written), do not expect a schema language |
| Does it need a cross-field comparison? | yes → host language; SHACL can only delegate via `sh:sparql`, JSON Schema and OWL cannot say it |
| Does it need to block at ingest? | yes → validator or host language; a graph engine's constraints apply only at query time |

Three rows matching appendix B's three measured findings: **checksums need a host language, cross-field comparison is the watershed, and when it surfaces matters more than whether it can be expressed.**

## Run it yourself

```bash
python3 -m cbg.standards --out runs/E-standards    # regenerate the register and check both directions
python3 -m cbg.standards --refresh                 # the only path that touches the network
```

Artefacts: `standards/links.json` (the link snapshot, committed) and `runs/E-standards/{metrics.json,report.md}`.

Add a standard to `REGISTER` that the text never mentions and the next run reports "registered but unused" — **which is why this list cannot inflate itself, and does not quietly expire.**

## Exercises

**One, judgement.** Someone recommends a "complete semantic stack": OWL 2 + SHACL + SPARQL + a triple store. Your constraints are "the renewal date may not precede the update date" and "the LEI check digits must be correct". Run them through this appendix's three columns: does the stack satisfy both? Where does the missing part have to be written?

**Two, hands-on.** Add a `"shacl-sparql"` entry to `REGISTER` with the token `sh:sparql` and the label `cited only`. Run it and see how many pages it counts; then change the label to `checked`, run again, and observe what changes in the output. Finally answer: **is the label for a person or for a machine? If only for a person, under what conditions does it become a lie?**
