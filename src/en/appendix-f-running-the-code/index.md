<!-- status: draft -->

# Appendix F　Running the Code

> **Thesis**: Every number in this book can be recomputed with one command, and a reader should not have to install ten packages to run one function.
>
> **Deliverable**: One environment note, one command table, one list of numbers that prove you ran it correctly

## You do not need to install anything

All of the code depends on the Python standard library and nothing else. Python 3.11 or newer is enough (measured here on 3.14.9). No numpy, no pandas, no ORM, no model client. That is not fastidiousness — it is so the cost of recomputing a number stays under ten minutes for anyone.

The only external dependency is data, and the data ships with the repository.

## Where things are

| path | what is in it |
|---|---|
| `cbg/` | the runnable package: constraints, policy, ablation, matching evaluation, degradation matrix, attribution, antipattern reproductions |
| `scripts/` | data fetching, bad-sample construction, the annotation server, the gate and the verify script |
| `data/case/` | the case slice: `lei.jsonl` (400 records), `sdn.jsonl` (19,635 listings), `manifest.json` |
| `bad_samples/` | 30 bad samples, each with a diagnosis, evidence and an assertion |
| `runs/` | per-chapter artefacts: `metrics.json` and `report.md` |
| `src/zh/`, `src/en/` | the manuscript, one directory per chapter |
| `annotation/` | the human-annotation round's pairs and codebook (prepared, not run) |

## Twenty-one commands, nineteen chapters and appendices B, C and E

| chapter | command | artefact |
|---|---|---|
| 1 | `python3 -m cbg.run --out runs/0-batch0` | admission/flag/refusal distribution and the ablation table |
| 2, 3 | `python3 -m cbg.minimal --out runs/2-minimal` | leave-one-out, the 5x5 matrix, rung costs |
| 5 | `python3 -m cbg.cost --out runs/5-cost` | the cost table, substitute ceilings, reference surface |
| 6 | `python3 -m cbg.insertion --out runs/6-insertion` | what each insertion point catches and which kinds it leaks |
| 7 | `python3 -m cbg.builder_gate --out runs/7-builder-gate` | mechanical verdicts and rejection reasons for 12 candidates |
| 9 | `python3 -m cbg.graph_query --out runs/9-graph-query` | four questions x three implementations, answers and costs |
| 13 | `python3 -m cbg.drift --out runs/13-drift` | drift between two batches, migration full vs incremental |
| 15 | `python3 -m cbg.ledger --out runs/15-ledger` | thirteen ledger lines: latency, throughput, review load, storage |
| B | `python3 -m cbg.expressions --out runs/B-expressions` | five expressions plus the difference table (JSON Schema flags 0, Python 168) |
| C | `python3 -m cbg.evallint --out runs/C-eval-templates` | four templates, plus a mechanical check of this repo's own 32 + 30 rows |
| 20 | `python3 -m cbg.exit_criteria --out runs/20-exit` | six exit signals, the verdict, four threshold flip points |
| E | `python3 -m cbg.standards --out runs/E-standards` | the standards register generated from the text, checked both ways |
| 14 | `python3 -m cbg.wiring --out runs/14-wiring` | three stores: tenant filter, empty-key normalisation, two deltas, three delete arms |
| 18 | `python3 -m cbg.operations --out runs/18-operations` | six patches in three columns, the provenance gate, four real anomaly buckets |
| 10 | `python3 -m cbg.workshop --out runs/10-workshop` | eighteen CQs resolved against the schema: answerable, blocked, never asked |
| 11 | `python3 -m cbg.extraction --out runs/11-extraction` | structural loss in two formats, span verification rate |
| 8 | `python3 -m cbg.entity_eval --out runs/8-entity-resolution` | four decision rules over 239 positives and 300 negatives |
| 12 | `python3 -m cbg.degradation --out runs/12-degradation` | the cost matrix of four degradation strategies |
| 16 | `python3 -m cbg.run --out runs/0-batch0-wo --without-ontology` | the arm with the constraints removed |
| 17 | `python3 -m cbg.attribution --out runs/17-attribution` | attribution distribution over the 30 samples |
| 19 | `python3 -m cbg.antipatterns --out runs/19-antipatterns` | the five reproductions' numbers |

Everything in one go, including the bilingual gate and both builds:

```bash
bash scripts/verify.sh
```

## Where the data comes from

Both files in `data/case/` are committed, so a clone is enough to run anything. They come from two public sources: GLEIF legal-entity registration (CC0 1.0) and the US Treasury sanctions list (a US government work). Sampling and field handling are documented in `data/case/README.md` and appendix D.

To fetch them again yourself (this overwrites `data/case/` and needs network):

```bash
python3 scripts/fetch-case.py
```

It does two things: pull 100 LEI records each from CN, DE, GB and RU; download the SDN, ALT and ADD tables and merge addresses by `ent_num`. Numbers can move after a refetch, because the sources update — which is why every number in this book names the run it came from.

## How to know you ran it right

Byte-identical output is not expected (timestamps and millisecond figures vary), but these numbers must match, and each comes from a different chapter:

| number | from | meaning |
|---|---|---|
| 40 → 0 | `runs/0-batch0/metrics.json` | injected faults silently admitted, both arms |
| 228 / 172 / 0 | same | real data admitted / flagged / refused |
| 0.305 | `runs/8-entity-resolution/metrics.json` | best rule's recall on alias resolution |
| 227 / 0 | `runs/19-antipatterns/metrics.json` | unanticipated faults, and how many constraints caught |

If they do not match, the usual cause is not broken code but different data or the wrong working directory — every command assumes the repository root.

## One environment trap (seen on the author's machine)

If your `PYTHONPATH` points at another Python version's `site-packages`, `python3 -m cbg.run` can fail with `ModuleNotFoundError` or import the wrong compiled artefacts. The workaround is to clear the variable for that command:

```bash
env -u PYTHONPATH python3 -m cbg.run --out runs/0-batch0
```

Every command in the chapters is written without the prefix. After drafting this page I deleted the prefix from every command and reran them: all passed. A stdlib-only module is unaffected by `PYTHONPATH`, so the prefix is only ever needed when importing third-party packages such as an imaging library or a model client. It was a leftover of one machine's setup and does not belong in a textbook.

## Running the exercises

Each chapter's hands-on exercise names a file: chapter 1 changes the normaliser in `cbg/lei.py`, chapter 12 adds a sixth constraint to `cbg/schema.py`, chapter 16 adds a sixth fault kind to `cbg/experiments.py`, chapter 17 edits the attribution map in `cbg/attribution.py`, chapter 19 adds a sixth reproduction to `cbg/antipatterns.py`.

Then run `bash scripts/verify.sh`. It walks the assertions, the word bands, the code-block equality and both builds, and when something breaks it tells you which class: `structure`, `code`, `length` or `terms`.

## It can also be installed, but it does not need to be

`pyproject.toml` declares no runtime dependencies, so `pip install -e .` buys you exactly one thing: a `cbg-run` command. The twenty-one commands above work as `python3 -m cbg.xxx`, and on a machine where installing is impossible (offline, locked down) the book loses nothing.

## The pasted code is checked, not copied

Each of fifteen chapters quotes one key function in full (chapter 1's `normalize_name`, chapter 2's `c2_cardinality_legal_name`, chapter 3's `c5_cross_field_status`, chapter 5's `runtime`, chapter 6's `decoding_violations`, chapter 7's `localisation`, chapter 9's `three_hop_collisions`, chapter 11's `extract_labelled_spans`, chapter 13's `apply_delta`, chapter 15's `validation_latency`, chapter 8's `normalize_v3`, chapter 12's `decide`, chapter 16's `build_faults`, chapter 17's `load_samples`, chapter 19's `s4_silent_infra`). They are not copied in by hand: every block carries a locator above it, of the form

```text
<!-- code: cbg/validate.py#decide -->
```

`scripts/check-pasted-code.py` imports that object, takes its source, compares it byte-for-byte with the block, and checks that both editions paste the same set of functions. Thirty blocks in all (fifteen functions, two languages); any drift turns `verify.sh` red. The check is the same demand chapter 1 makes of claims: **a conclusion with provenance can be re-checked.**

## Why this page exists

"The code is in the repository" and "the reader can run it" are different claims. The first needs files to exist. The second needs five things: what to install (nothing), where the data is (in the repo), which command to run (six of them), whether it worked (four numbers), and what to do when it breaks (`verify.sh`'s error classes).

Remove any one of the five and the reader stops at the first step — and then takes your numbers on faith. That is the outcome I want least.
