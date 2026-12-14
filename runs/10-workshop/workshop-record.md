# Workshop record (chapter 10)

| stage | time box | what it must produce | artefact |
|---|---|---|---|
| S0 | 15 min | corpus in hand: one batch, pinned, with its licence | `runs/10-workshop/workshop-record.md` |
| S1 | 60 min | eighteen competency questions, ranked by who will read the answer | `runs/10-workshop/cq-template.md` |
| S2 | 30 min | classes and relations derived from the questions | `runs/10-workshop/workshop-record.md` |
| S3 | 30 min | the fields no question needs, listed and left out | `runs/10-workshop/workshop-record.md` |
| S4 | 30 min | the blocked questions, with the source each one would need | `runs/10-workshop/workshop-record.md` |
| S5 | 15 min | the six tests of chapter 4 answered in writing | `runs/10-workshop/workshop-record.md` |

## Outcome of this session

- questions: 18 (15 answerable, 3 blocked)
- fields demanded: 13 of 18 (5 never asked for)
- relations demanded: @address_history, @alias->entity, @alias->listing, @entity->entity

## Fields no question needs

category, corroborationLevel, headquartersAddress, initialRegistrationDate, registeredAs

Still read by a constraint (so not droppable): category (C3), headquartersAddress (C3), initialRegistrationDate (C4), registeredAs (C3)

Needed by no question and no constraint: corroborationLevel

## Blocked questions

- CQ13 Who is the legal parent of this entity? needs parentLei
- CQ14 What is the ownership chain up to the ultimate parent? needs parentLei
- CQ16 What was this entity's address at a given date? needs @address_history
