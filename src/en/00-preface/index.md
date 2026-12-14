<!-- status: draft -->

# Preface

> **Thesis**: The book makes one claim: in an LLM application an ontology is a contract layer, not a knowledge source, and its value can only be shown by task evaluation.
>
> **Deliverable**: A reader can decide, from this page alone, whether the book is for them and where to start

## One supplier, three systems, three spellings

A supplier appears as `PUBLIC JOINT STOCK COMPANY SEVERSTAL` in the procurement system, as `ПАО «Северсталь»` on the sanctions list the compliance team subscribes to, and as `Публичное акционерное общество "Северсталь"` in the Russian-language filing it was copied from. All three people copied correctly. All three files are originals. The risk system ran an exact match and reported "not on the list".

That is not a hypothetical. The case data in this book holds 400 legal-entity records, and **202 of them have a legal name containing non-ASCII characters**. Of those 400, 118 carry self-declared alternate names (240 rows in total), and after the name normaliser runs, **91 legal names collapse to the empty string** — 81 of them recoverable through an alias. Whether a name collapses depends entirely on its script: Latin names survive, Cyrillic names do not.

On the other side of the join: of the 400 entities, 12 can be matched to an entry on the U.S. Treasury list, and **11 of those 12 are matched through an alias**. Compare legal names alone and recall is 1 in 12. The report the system currently produces says "zero misses" — because the two strings it compared were never the same thing.

Those three numbers — 202, 91, 11 of 12 — come back throughout the book. Their job is not to alarm you. Their job is to turn "put an ontology in front of the model", which sounds like an architecture decision, into a list you can check line by line: which name collapsed, which alias rescued it, which match is actually wrong.

## What this book is not

Drawing the border first is more useful than promising anything.

**Not a history of ontology.** The line from Aristotle to Guarino is interesting and it will not change whether you add a `lei` column to the `supplier` table tomorrow. Concepts are introduced here only when something has to explain why an artefact must stand in for an unreproducible output.

**Not an OWL reference.** The five constraint kinds used here — type, cardinality, range, temporal, cross-field — are expressed in a 68-line module and run against 400 real records. OWL 2 contains considerably more, and most of it is irrelevant the first time "one supplier, three spellings" bites you. When you do need the whole thing, the specification is more accurate than any second-hand account, including this one.

**Not a tool shoot-out.** Pydantic, JSON Schema, SHACL and property graphs appear in appendix B, compared on how they express the same constraint and what each expression costs. No recommendation badges. Tool choice depends on your team, your deployment and your auditors, and I know none of those.

**Not prompt engineering.** Prompts move averages; they do not settle whether two strings denote one legal entity. Chapter 16 shows this with a real ablation: swapping the model, rewriting the prompt and adding post-processing each fail to catch a single one of 40 structural faults.

## The claim, and what follows from it

> In an LLM application an ontology is a **contract layer**, not a knowledge source. It turns unreproducible model output into an engineering artefact you can deliver, audit and roll back.

The corollary matters more than the claim: **an ontology's value can only be shown by task evaluation; an ontology without an evaluation is a liability.**

The temptation in a book about ontologies is to treat one as an intellectual artefact — the finer the grain, the more levels, the more professional it looks. This book goes the other way. An ontology with no failing test attached is spending your money, occupying your maintenance window, and becoming the obstacle at the next requirement change. Chapter 4 gives a six-criterion card for deciding whether a specific situation deserves one; its third criterion asks whether a test exists that could fail. Most candidates do not survive that question.

Someone will object that database constraints, foreign keys and ETL checks can do all of this. The objection is right, and chapter 6 is the answer to it: whatever the database can enforce should be enforced there, and what this book argues against is shoving checks that belong to the constraint layer into a prompt and asking a stochastic model to carry responsibility for a deterministic question. The ontology is left with the three things a database cannot express — cross-source identity, temporal reasoning, and the auditability of "which version of the rule produced this conclusion".

## Three readers, and who should close the book

**You have shipped an LLM application and been bitten once.** You built a question-answering or extraction system, it looked right at launch, and one day you could not answer "which version of the data and which rule produced this conclusion?" The book is written for you, and every chapter is judged by whether you can act on it immediately.

**You have been told to "put a knowledge graph in" and you hold the budget.** You are not sure where it should go. Chapters 4 and 5 deal directly with cost structure and with reasons to refuse; the argument against building is as long as the argument for.

**You have to judge whether a team's plan is sound.** Chapter 17 offers a report structure you can take into a meeting: four metrics with their own denominators, the attribution walk, and what three readers (engineering, compliance, management) each need to see. Its real value is the section listing what was *not* measured, which most reports bury.

**Close the book if** you want prompt tricks, an OWL tutorial, or a silver bullet that generates an ontology automatically and wires it in. All three needs are real; none is in range here. The third one has an answer in chapter 19, where five antipatterns show how that automation makes systems worse.

## The bilingual rule

The Chinese edition is the source. The English edition is a **rewrite**, not a translation, because the sentence that explains a mechanism has a different shape in each language: Chinese advances by stacking short clauses, and English written that way falls apart. The arguments must match; examples may differ; syntax is rebuilt.

The price is writing every argument twice, and it is a priced choice rather than an oversight. Three things are enforced by the gate: **code blocks must be byte-identical** in both editions (hence code and comments are English), the set of referenced figures must match, and every term pair in the glossary must appear in both appendices A. One command checks all of it: `bash scripts/verify.sh`.

## Every number can be recomputed

There is no "approximately" and no "typically" in this book. Each number has a command behind it, its output lands in `runs/`, and it is committed with the repository.

```bash
python3 scripts/case-stats.py        # 案例数据的每一个数字
python3 -m cbg.run                   # 第 1、16 章：无本体臂 40/40，有本体臂 0/40
python3 -m cbg.entity_eval           # 第 8 章：三臂对照，精确率与召回
python3 -m cbg.degradation           # 第 12 章：四种策略的 16 格矩阵
```

Environment and expected numbers are in appendix F. Nothing needs installing; it is all standard library.

This also means you will see the book admit what it has not measured. Chapter 17 has four metrics, and **extraction accuracy is blank** — the extraction pipeline is not written yet. A blank is more honest than a number that does not come from this repository.

## Three places the book refuses to fool itself

The book argues that a conclusion with provenance is one you can check, so it has to apply that rule to itself.

**One: a bad sample carries an assertion.** Each of the 30 samples in `bad_samples/` has a diagnosis, the evidence, and an assertion that must fail if the sample is wrong. A diagnosis alone is an opinion.

**Two: an experiment that could not be run is reported as not run.** Chapter 8 was going to include a 60-pair human annotation round. The tooling was built — packet, codebook, per-person tokens, a server that keeps answers off the browser. It was dropped: the two sources share no identifier, deciding a pair needs domain knowledge, and roughly a quarter of the sample is Russian. A round labelled by people without that background produces numbers that mean nothing. The tools stay in the repository with a note saying *prepared, not executed*, and chapter 8 uses mechanical ground truth instead: the registry's own declared alternate names, 239 of them.

**Three: a difference is not a benefit.** Chapter 16's headline number is that silent acceptance falls from 40 to 0. That chapter says, repeatedly, that this is a difference and not a benefit. A benefit would be the losses you avoided or the incident reviews you did not hold. The book does not measure that, and does not pretend to.

## Where the five constraint kinds come from

The constraint layer checks five kinds: type, cardinality, range, temporal, cross-field. They were not copied from a methodology. They were written one at a time against 400 real records, and then observed for how often they fire.

The firing counts are: type 0, cardinality 0, range 0, temporal 0, cross-field 172. The first four never fire on this data; the fifth fires 172 times. That distribution is itself a finding: **the place you expected trouble is quiet, and the place that breaks has no check.** The first four are not useless — they catch 24 of the 40 faults in chapter 16 — but on real records they stay silent.

A team that writes checks without counting how often they fire ends up with rules that look complete and have never once run. Chapter 12's 16-cell matrix exists to separate "does the rule fire" from "what happens when it does".

## Terms and time

Three words mean one thing throughout, with the English term given at first use: **entity** (a legal entity, not a database row), **ontology** (the whole set of declarations in this contract layer, not a graph database), **constraint** (a check that can be violated, and whose violation can be observed). Appendix A is the full glossary, and the gate checks that every pair appears in both editions.

Time has to be labelled too. The case data was sampled from the golden copy published 2026-12-12. Refetching today yields different numbers: the registry changes daily and the sanctions list sometimes changes several times a day. Every time-dependent number in the book says which batch it came from. That is not a disclaimer; it is the precondition for recomputation. If your copy is not this batch, `fetch-case.py --check` will tell you.

## How every chapter is built

Each chapter opens with three pieces of metadata: **thesis** (what it proves, in one sentence), **deliverable** (what checkable thing you hold afterwards), and **status**. Status takes two values: `outline` means the page currently holds only a thesis, `draft` means prose exists. `scripts/verify.sh` prints every page with its status, word count and verdict, so you can always see what the book really is, including the part that is not written.

Two things always follow the prose: a set of **measured numbers** (linked to artefacts under `runs/`) and two **exercises**, one to judge and one to do. The exercises are not decoration. The one in chapter 12 asks you to reorder the five checks and watch the false-positive rate move; you finish holding a number that differs from the book's, and that is what understanding the chapter looks like.

## How to read it

If you want the shortest path to action: 1 → 4 → 8 → 12 — what the failure looks like, whether to build, how to align, how to block.

If you build systems: 1 → 12 → 16 → 17 is a connected chain — constraints, degradation, ablation, reporting.

If you have to deliver a system: add 11, 14 and 15, on the pipeline, the wiring, and the cost and latency account. Those three are still outlines, and their pages say so at the top. The book does not hide that.

## One limit worth stating plainly

The case rests on two public sources: GLEIF's legal-entity registry and OFAC's sanctions list. They can demonstrate **mechanism** — whether a constraint silently passes a record, whether the order of two normalisation steps moves the false-positive rate, how many records each of four degradation policies refuses on real data. They cannot demonstrate **production accuracy**: the candidate pool is not a top-k, the sample is not random, and the one-in-four Russian share was chosen deliberately.

Where these two sources can prove something, the book gives a number. Where they cannot, it says *not measured*. Appendix D draws that line.

No real client dataset is used, either: it cannot be published and you cannot recompute it. The two public sources are imperfect — no shared identifier, too much Russian, and the sanctions list mixes in individual persons — but anyone can rerun them. Being honest and being representative are different properties, and appendix D keeps them apart.

## Licence

The text (this page and the whole book) is CC BY-NC-SA 4.0: read it, quote it, translate it, teach from it, with attribution, non-commercially, share-alike. The companion code is Apache-2.0 and may go straight into a commercial system. The case data is under neither licence; its sources and terms are in appendix D. The asymmetry is deliberate — the argument should travel freely, the engineering base should be usable.
