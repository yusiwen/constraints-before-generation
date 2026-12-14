<!-- status: draft -->

# Chapter 10　The Modeling Workshop

> **Thesis**: Write the twenty questions the business must answer first, then derive classes and relations. Done the other way round you get a handsome graph nobody uses.
>
> **Deliverable**: A competency-question template and a full record of one workshop

## The order is the decision

The first choice in building an ontology is not which tool, it is **what you ask first**. Two orders, both internally consistent, and only one of them can be checked:

**Data first**: pull the fields out of the source, look for one-to-many shapes and sub-structures like addresses, draw classes and relations from that. This way is smooth and needs almost no meeting — the price is that **nothing in the resulting diagram is required to answer any question**. It can never be wrong and never gets used, because nobody knows what to ask it.

**Questions first**: write down the questions the business must be able to answer, then work backwards to the fields and relations each one needs. This way is hard, because somebody has to actually know what the business wants — but every step has an acceptance test: **whether a question's answer can be computed from the model is decidable.**

This book takes the second, and makes it computable: eighteen questions live in code, and the module resolves each one against the record schema and reports three numbers.

## Eighteen questions, three columns

The template has three columns: id, question, **what it needs**. The third column is the point — **a question whose third column you cannot fill is not a question, it is a wish.**

| id | question | needs |
|---|---|---|
| CQ01 | Which LEI belongs to this legal name? | legalName |
| CQ02 | Which entities does this alias resolve to? | otherNames + alias→entity |
| CQ03 | Is this LEI well formed and still issued? | lei, registrationStatus |
| CQ04 | Which jurisdiction is this entity registered in? | jurisdiction |
| CQ05 | When does this registration come up for renewal? | nextRenewalDate, lastUpdateDate |
| CQ06 | Which entities match a sanctions listing by name? | otherNames + alias→listing |
| CQ07 | Which entities have an address in country X? | legalAddress |
| CQ08 | Which entities changed status since date D? | lastUpdateDate, registrationStatus |
| CQ09 | Which aliases are not written in Latin script? | otherNames, legalNameLang |
| CQ10 | Which entities are flagged non-conforming? | conformityFlag |
| CQ11 | Which entities are ACTIVE with a LAPSED registration? | entityStatus, registrationStatus |
| CQ12 | Which entities have no alias at all? | otherNames |
| CQ13 | Who is the legal parent of this entity? | **parentLei (absent)** |
| CQ14 | What is the ownership chain up to the ultimate parent? | **parentLei (absent)** |
| CQ15 | Which entities were registered before 2015? | creationDate |
| CQ16 | What was this entity's address at a given date? | **address history (absent)** |
| CQ17 | Which legal forms dominate in each jurisdiction? | legalForm, jurisdiction |
| CQ18 | Which entities appear both on a sanctions list and in the registry? | lei + alias→listing |

Three numbers come out: **18 questions, 15 answerable from fields, 3 with nothing to answer from**; the record has **18 fields, 13 asked about, 5 never asked about**; four relations are demanded (three buildable, one with no data behind it).

## The three unanswerable questions are worth the most

The three questions that cannot be answered are not a failure; they are **the three sentences most worth saying about this batch**:

- CQ13 and CQ14 need a **parent** (`parentLei`), and this batch of GLEIF records has no such field;
- CQ16 needs **address history** (the address on a given date); the record keeps the current address only.

Together they say one thing: **the greatest gain from writing the questions first is discovering what is missing, not what is present.** The data-first order cannot discover these three, because the diagram has no place from which somebody would think to ask.

There is a second layer: full GLEIF does carry parent relationships (Relationship records), but this 400-record batch did not fetch them. So the right handling is not "drop the question" but **writing the missing source into the deliverable**: CQ13 and CQ14 need a second dataset, not a second diagram. **That is the price of questions first: it forces you to name the questions this phase cannot answer.**

## The price of data first: five fields nobody asks about

The numbers in the other direction are sharper. Of the 18 fields, **5 are needed by no question at all**: `category`, `corroborationLevel`, `headquartersAddress`, `initialRegistrationDate`, `registeredAs`.

They cannot all be deleted, because **constraints read fields too**: `initialRegistrationDate` is read by C4 (temporal order), `category`, `headquartersAddress` and `registeredAs` by C3 (range). Exactly **one** field is needed by neither question nor constraint: `corroborationLevel`.

That four-to-one result is the most useful lesson here: **"no business question needs it" does not mean "deletable".** Whether a field stays passes two gates — the question gate (does anyone ask) and the constraint gate (does any rule read it). **Pass only the first and delete, and what you deleted is validation power**: without `initialRegistrationDate`, C4 can no longer judge temporal order.

The converse holds and matters more: **fields that pass the constraint gate and fail the question gate are where a model inflates.** Each of them has a "might be useful" argument and no question compelling it to stay. This chapter's move is to list them explicitly (the module yields them) and let a person decide how many stay — **listing them is itself the gain**, because the next person who proposes "let us build a few more tables" will see the list.

## Who wrote the eighteen questions

This has to be answered, or the list becomes a page the modeller made up alone. The eighteen here come from three groups, roughly in the ratio three to three to one:

**The people who read the answers** (compliance, risk, procurement) write the ones **with a subject and a name**: "Zhang checks whether a supplier is on the sanctions list, so he asks me every Monday". Those land on CQ02, CQ06, CQ10, and they carry an implicit acceptance test — **that person will actually come and look**.

**The people who work the data** write the ones **with a field name**: "does this LEI's check digit hold", "which aliases are not Latin script". CQ03, CQ09, CQ12. These are easy to write and easy to overvalue: **they ask whether the data is tidy, not whether the business can decide something**.

**The modeller** writes the ones **with structure**: "does this entity have a parent", "what does the ownership chain look like". CQ13, CQ14 — and those are two of the three unanswerable ones. Not a coincidence: **what the modeller can imagine and the data does not hold is exactly what questions-first exposes.**

So the recommended mix: **the readers write more than half, the data people three tenths, the modeller no more than one tenth.** The modeller's few are not unimportant; they are just the ones most easily mistaken for requirements when they are really forecasts of what is missing.

## The question list is the first regression set

A finished CQ has three parts: id, question, what it needs. Those three together **are already an executable test** — "as CQ02: which entities does this name resolve to" has a computable answer, and it can be compared across model revisions.

So this chapter's CQ list and chapter 16's 40 injected faults are two ends of one thing: **CQs test whether it can answer, faults test whether a mistake gets caught.** The former is written before modelling, the latter built before validation. Both must be reproducible — **only what can be computed earns a place in the list; what cannot (like CQ13) goes into the "missing source" table**.

That mapping has a practical benefit: when the model changes you do not ask "did we break it", you run the eighteen questions and **an answer that changed has changed.** Chapter 13's drift comparison arrives here half a year earlier — **the earliest form of drift is the same question getting a different answer.**

## How CQ09 got asked

One of the eighteen is "which aliases are not written in Latin script?" It was not invented by the modeller; it was **forced by numbers** — chapter 9's 92 alias rows that normalise to empty, chapter 14's 183 copy entries sharing that empty key.

Written down as a CQ, it changes two things at once. It adds a field to the list — `legalNameLang`, which nobody had asked about and which sat in the "might be useful" column — and **it turns "empty key after normalisation" from an implementation detail into a business question**: the answer to "which aliases are not Latin script" includes 93 entities sharing one key, and that is something compliance has to answer, not a matter of code style.

**That is the difference between a CQ and a bug report**: the bug report says "the empty key makes a lookup return 93 rows", the CQ says "our alias resolution has to work on non-Latin names". Whoever fixes the bug is done when it is fixed; whoever answers the CQ first has to decide what "work" means — and that decision is usually what gets the constraint right.

**The practical lesson: write the question, then fix the implementation.** Done the other way round, the question gets written to match the current behaviour of one line of code, and then it is always answered correctly and never discovers anything.

## After the workshop, the first thing

Do not draw the diagram first. The first thing is **to route the eighteen CQs to two downstream stages**:

**The fifteen answerable ones** go to chapter 12 — each needs a constraint or an assertion watching it, and if none does, a field was modelled that nobody validates. **The three unanswerable ones** go to chapter 11 — they decide whether the next extraction fetches one more field, and what the deliverable says if it cannot, rather than whether this phase's model gets one more class.

That routing connects the workshop's output straight to the later chapters: **the answers must be computable (chapter 12), the gaps must name their source (chapter 11).** A workshop that does neither produces the diagram nobody uses — the counter-example from the start of this chapter.

## Time boxes: three hours, six stages

The commonest way a workshop fails is by becoming a discussion. So the record template gives every stage a **time box** and a **mandatory artefact**:

| stage | time | what it must produce | artefact file |
|---|---|---|---|
| S0 | 15 min | one corpus, pinned, with its licence | workshop-record.md |
| S1 | 60 min | eighteen business questions, ranked by who will read the answer | cq-template.md |
| S2 | 30 min | classes and relations derived from the questions | workshop-record.md |
| S3 | 30 min | fields no question needs, listed, with a decision on each | workshop-record.md |
| S4 | 30 min | the unanswerable questions, and the source each one needs | workshop-record.md |
| S5 | 15 min | chapter 4's six tests answered in writing | workshop-record.md |

Six steps, three hours. **Every stage must leave a file** — the chapter's one hard rule about process, on the grounds that **a stage with no artefact is a conversation**. The module's last step checks exactly that: **6 stages declared, 6 artefacts present**.

The check is weak (it only counts whether files exist), but it blocks a very common failure: the workshop ends, and next morning somebody asks in the channel "which exact version did we agree on last time" and nobody can answer. **The time box and the artefact column together are the acceptance criteria of a workshop.**

## Reading fields off the rules: making "who uses it" queryable

That four-to-one judgement rests not on memory but on a hand-written table of "which constraint reads which field" (`CONSTRAINT_NEEDS`). The table has to be maintained by hand, because a constraint takes a dict: **the field dependency is not in the function signature and cannot be reflected.**

Honest about it: the table is hand-written this chapter and **has no automated check**. Its value is that it exists — the moment it was written down, somebody could ask "does C3 really read `legalForm`", a question nobody had asked before. **If it is wrong, the consequence is one or two retention decisions about fields, not data correctness**; so the chapter adds no assertion for it and simply puts it where a person can read it.

## Deriving the model

<!-- code: cbg/workshop.py#resolve -->
```python
def resolve(records: list[dict]) -> dict:
    fields = schema_fields(records)
    known = set(fields)
    demanded: set[str] = set()
    relations: set[str] = set()
    blocked: list[dict] = []

    for cid, question, needs in COMPETENCY:
        missing = []
        for token in needs:
            if token.startswith("@"):
                relations.add(token)
                if token in ("@address_history",):
                    missing.append(token)
            elif token in known:
                demanded.add(token)
            else:
                missing.append(token)
        if missing:
            blocked.append({"id": cid, "question": question, "missing": missing})

    unused = sorted(known - demanded)
    needed_by_nobody = [f for f in unused if f not in CONSTRAINT_NEEDS]
    unused_but_constrained = {f: CONSTRAINT_NEEDS[f] for f in unused if f in CONSTRAINT_NEEDS}
    return {
        "unused_but_constrained": unused_but_constrained,
        "needed_by_nobody": needed_by_nobody,
        "needed_by_nobody_count": len(needed_by_nobody),
        "fields": len(fields),
        "demanded": sorted(demanded),
        "demanded_count": len(demanded),
        "unused": unused,
        "unused_count": len(unused),
        "relations": sorted(relations),
        "questions": len(COMPETENCY),
        "blocked": blocked,
        "blocked_count": len(blocked),
        "answerable_count": len(COMPETENCY) - len(blocked),
    }
```

The part worth reading is the **`@` prefix**: tokens with `@` are relations, without are fields. That distinction separates `otherNames` (a field) from `@alias->entity` (a relation) — **the same word can be an array field or an edge**, and in a model they are entirely different things: a field is an attribute, a relation has to be built. Chapter 14's three-store wiring works precisely because that split was made correctly here.

## Run it yourself

```bash
python3 -m cbg.workshop --out runs/10-workshop    # eighteen questions resolved against the schema
```

Artefacts: `runs/10-workshop/cq-template.md` (the template), `workshop-record.md` (this session's record), `metrics.json` and `report.md`.

Porting it, **the only thing to rewrite is the eighteen lines of `COMPETENCY`**, plus the artefact paths in `STAGES`. The rest is general: the resolution logic does not look at the domain.

## The opening line of a workshop

If you keep one sentence, keep this: **open by asking "who will read this answer", and require every question to fill it in.**

That one question eliminates a whole class immediately — the "it would be nice to have" questions. They are not bad questions, but they inflate the model: each one costs a field, a table, a person to maintain it. **The eighteen are ranked by who will read the answer, not by whether it is technically answerable**, because an answer nobody reads becomes, in the end, something nobody dare delete (the constraint that nobody can challenge and nobody can remove in chapter 18 usually has its root here).

## A minimum standard

If you take away one rule, take this: **every question on the list must be a sentence someone can ask, with an answer that can be computed.** If you cannot write the sentence it is a topic; if no answer can be computed it is a missing source; neither belongs in this table.

The rule is also a sieve: it removes the "would be nice" questions and the "technically answerable" ranking, and what remains — a dozen or so — is the whole scope of the next phase's modelling.

## Exercises

**One, judgement.** Somebody proposes dropping `corroborationLevel` from the model because "no question needs it and no constraint uses it". Agree? If you keep it, write a question for `COMPETENCY` (with who will read the answer); if you drop it, say how that decision will be remembered a year from now.

**Two, hands-on.** Add three questions you would ask to `COMPETENCY` and rerun. Record how `demanded_count`, `unused_count` and `blocked_count` move. Then answer: **of your three, how many can be answered from the existing fields? If none can, what should your workshop deliver this phase?**
