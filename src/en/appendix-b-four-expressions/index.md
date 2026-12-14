<!-- status: draft -->

# Appendix B　One Constraint, Four Expressions

> **Thesis**: One constraint — effective date not later than expiry date — written in OWL, SHACL, Pydantic and a property graph, compared on what each can and cannot say.
>
> **Deliverable**: Five expression files (under `expressions/`, JSON Schema included as a fifth point of comparison) and a difference table, two of whose findings are measured rather than argued

## The constraint

"Effective not later than expiry." On this data it lands on two fields: `lastUpdateDate ≤ nextRenewalDate`.

The rule is violated **168 times** in 400 records — the same inverted-renewal rows chapter 19 uses as an antipattern. Whether the rule is right does not matter here; the appendix compares **expressions**, and a constraint that fires 168 times exposes the differences between them far better than one that never fires.

The expressions are generated into the repository:

```
expressions/effective-not-after-expiry.pydantic.py
expressions/effective-not-after-expiry.jsonschema.json
expressions/effective-not-after-expiry.shacl.ttl
expressions/effective-not-after-expiry.owl.owl.ttl
expressions/effective-not-after-expiry.cypher.cql
```

## The difference table (measured)

| Expression | Lines | How the comparison is said | Runnable here | Flagged |
|---|---|---|---|---|
| Pydantic | 15 | delegated to the host language (Python code) | no | — |
| JSON Schema | 15 | **cannot say it** | yes | **0** |
| SHACL | 19 | delegated to SPARQL (`sh:sparql`) | no | — |
| OWL | 18 | **cannot say it** (only SWRL can, and SWRL is not OWL DL) | no | — |
| Property graph (Cypher) | 3 | native to the language (`WHERE`) | no | — |

Only the JSON Schema column says "yes" to runnable — because of chapter 5's own constraint (`dependencies = []`), pydantic, rdflib and any graph engine are absent from this repository. So the appendix implements the **subset interpreter** for JSON Schema: forty lines, supporting exactly the keywords this schema uses. **Behind every "declarative" expression somebody wrote an interpreter** — that is conclusion number one.

## The central measurement: JSON Schema reports 0, Python reports 168

Same data, same constraint: Python flags **168 violations**, JSON Schema flags **0**.

That zero is easy to misread: it looks like "the data is clean" but means "**this language has no word for it**". JSON Schema (draft 2020-12) has no keyword comparing two fields — `exclusiveMinimum` compares a field against a constant, not against another field. The `then` branch in this schema holds nothing but a `$comment`:

```json
"allOf": [
  {
    "if":   { "required": ["lastUpdateDate", "nextRenewalDate"] },
    "then": { "$comment": "no comparison primitive exists; see shacl/cypher arms" }
  }
]
```

**This is not a badly written schema; it is a schema for something the language cannot say.** Four of its fifteen lines are holding space for that absence.

The most valuable line in this appendix: **"declarative" does not mean "able to express your constraint".** Structural languages are good at "this field must exist, must have this type, must match this pattern"; the moment the constraint needs a **cross-field comparison** or a **checksum**, they fall back to a host language.

## SHACL's choice: delegation

SHACL has somewhere to put the comparison, but the way it gets there is **smuggling it into a SPARQL query**:

```turtle
sh:sparql [
    sh:select """
        SELECT $this ?lastUpdate
        WHERE {
            $this ex:lastUpdateDate   ?lastUpdate .
            $this ex:nextRenewalDate ?nextRenewal .
            FILTER ( ?lastUpdate > ?nextRenewal )
        }
    """ ;
] .
```

Against a native single-value constraint (`sh:minInclusive` and friends), this shape is five times the lines, and every extra line is "translate language A's constraint into language B's query". **The price of delegation is two sources of truth**: the shape describes part of it, the query describes the rest, and the two can contradict each other.

This arm is **not run** here (it needs rdflib + pyshacl). Its "Flagged" cell is empty, not zero — and in a ledger those are different things (chapter 15's "declared" label).

## OWL: not even a place to delegate

OWL 2 DL cannot write this constraint either. It can put a data range on a single property (`xsd` facets), but it has **no cross-property comparison** construct. The nearest thing is a SWRL rule:

```
Registration(?r) ^ lastUpdateDate(?r, ?a) ^ nextRenewalDate(?r, ?b) ^
swrlb:greaterThan(?a, ?b) -> ex:EffectiveAfterExpiry(?r)
```

And SWRL is not OWL DL; most reasoners do not implement it. So `expressions/effective-not-after-expiry.owl.owl.ttl` contains a structural declaration (classes, cardinality) plus that SWRL rule as a comment — it states plainly that OWL cannot say this.

Putting OWL next to JSON Schema is instructive: two languages both marketed as ontology/schema languages, and neither can express a cross-field comparison. **Expressing constraints has nothing to do with being an ontology language**, and everything to do with having an executor that can compare.

## Property graph: the comparison lives in the query, not the model

Cypher, three lines:

```cypher
MATCH (r:Registration)
WHERE r.lastUpdateDate > r.nextRenewalDate
RETURN r.lei AS lei, r.lastUpdateDate AS lastUpdate, r.nextRenewalDate AS nextRenewal
```

Shortest, and clearest: **comparison belongs to the query language, not to the graph model.** A property graph (nodes, edges, properties) has no "constraint" construct; the constraint sits in `WHERE`, which means it applies only when someone runs that query — no ingest check, no refusal, just a report.

That also explains why chapter 9's conclusion holds: the graph's contribution is **writing the path down**, not nailing rules in place. Nailing rules down needs something outside Cypher — a constraint declaration, a trigger, or the application layer.

## The second thing none of them can say: check digits

The second measurement is blunter. Chapter 2's C1 requires LEI check digits. Take `08J21IH6Q4W00ZCQXZ23` and change the last digit:

- Python's C1: **1 violation** (the checksum no longer computes);
- JSON Schema's `pattern: "^[A-Z0-9]{18}[0-9]{2}$"`: **accept**.

A regex checks shape; a modulus needs a host language. Of the five expressions, only Pydantic can compute a checksum — and therefore it is no longer declarative.

## Read the table for who executes, not for line counts

The five expressions differ little in lines (3 to 19); what separates them is **who executes the constraint**:

| Expression | Executor | When a violation surfaces |
|---|---|---|
| Pydantic | the Python interpreter (your code) | raising at construction |
| JSON Schema | a validator (the forty lines written here) | at validation; **cross-field comparison is yours to add** |
| SHACL | a SHACL engine plus a SPARQL engine | at validation; two semantics to keep aligned |
| OWL | a reasoner, and one that implements SWRL | at reasoning; **most do not** |
| Property graph | the graph engine, at query time only | at query time; **nothing blocks at ingest** |

Three conclusions:

1. **The more declarative the expression, the more it depends on an interpreter**, and the interpreter's keyword subset decides what you can say.
2. **Cross-field comparison and checksums are the watershed**: whatever expresses them is delegating the comparison somewhere.
3. **"When does it surface" matters more than "can it be expressed"**: a property graph can express this constraint, but only at query time — which is exactly where chapter 12's 16-cell matrix starts.

## Conclusion: choosing an expression is choosing two things

**One, who executes the comparison.** Host language (Pydantic), validator (JSON Schema), query engine (SPARQL / Cypher), reasoner (OWL). The difference is not syntax sugar but **what you hold in your hand when it fails**: the host language gives you an exception and a stack, the validator an error path, the query engine a report, the reasoner a new fact.

**Two, when the error surfaces.** Ingest, validation, query — three moments, three costs. This book's position (chapter 6) is that earlier is better, and the latest moment — query time — is precisely where "graph constraints" live.

As for which is best, the appendix offers no answer, because the answer depends on your error tolerance and your existing execution environment. **What it offers is those five files to take and modify, and a table that marks the cell where the language cannot say the thing.**

## Run it yourself

```bash
python3 -m cbg.expressions --out runs/B-expressions   # writes five expressions and the difference table
```

Artefacts: the five files under `expressions/`, plus `runs/B-expressions/metrics.json` and `runs/B-expressions/report.md`. The JSON Schema arm runs through this appendix's subset interpreter; the other four **do not run here**, and their cells are empty rather than zero.

## Exercises

**One, judgement.** Your team wants to describe a contract's constraints in JSON Schema: "the signing date may not be later than the effective date" and "the amount must equal the sum of the line items". Which one can JSON Schema express, and which can it not? If not, which layer would you put that constraint in, and why?

**Two, hands-on.** Change `expressions/effective-not-after-expiry.jsonschema.json` to use a `$data` relative reference (a proposal, not a standard). Then run it through this appendix's `validate_subset` and record whether it errors, ignores, or silently passes. Then answer: **for a user, is an unimplemented proposal different from something the language cannot say at all?**
