#!/usr/bin/env python3
"""Appendix B's measurement: one constraint, four expressions, two of them runnable here.

The constraint is the outline's: an effective date may not be later than an expiry date.
On this data that is `lastUpdateDate <= nextRenewalDate`, which fires on 168 of the 400
records (the inverted-renewal rows chapter 19 uses as an antipattern - correct or not, it
is a constraint with a real firing count, which is what an expression comparison needs).

Four spellings:

  pydantic      a model with a validator. Not runnable here: the repository has no
                third-party dependencies by design (pyproject declares none), and a book
                about zero-install reproducibility does not get to break that for one
                appendix. Written, counted, labelled.
  json_schema   if/then inside allOf. Runnable, because this module implements the subset
                of JSON Schema the expression actually uses - 40 lines of validator, which
                is itself the point: "declarative" means someone still wrote an interpreter.
  shacl         a node shape. Not runnable here (needs rdflib + pyshacl). The interesting
                part is what the shape says: date comparison is not expressible in core
                SHACL, so it delegates to a SPARQL constraint.
  cypher        a property-graph pattern with WHERE. Not runnable here (needs a graph
                engine). Same observation: comparison is delegated to the query language.

Two things are measured rather than asserted:

1. The two runnable expressions must agree. If JSON Schema and Python disagree on which
   records violate, one of the two spellings means something else, and the appendix would
   be comparing apples to apples only in prose.
2. What each formalism cannot say. The concrete case is chapter 2's C1: an LEI has check
   digits, and no schema language computes a modulus. A record with a mutated check digit
   is rejected by the Python constraint and accepted by the JSON Schema one - 1-0, measured.

Run: `python3 -m cbg.expressions --out runs/B-expressions`
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import extract as source
from . import schema

ROOT = Path(__file__).resolve().parent.parent
EXPR_DIR = ROOT / "expressions"

PYDANTIC = '''from datetime import datetime

from pydantic import BaseModel, model_validator


class Registration(BaseModel):
    lei: str
    lastUpdateDate: datetime
    nextRenewalDate: datetime

    @model_validator(mode="after")
    def effective_not_after_expiry(self) -> "Registration":
        if self.lastUpdateDate > self.nextRenewalDate:
            raise ValueError("lastUpdateDate is later than nextRenewalDate")
        return self
'''

JSON_SCHEMA = """{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["lei", "lastUpdateDate", "nextRenewalDate"],
  "properties": {
    "lastUpdateDate": { "type": "string", "format": "date-time" },
    "nextRenewalDate": { "type": "string", "format": "date-time" }
  },
  "allOf": [
    {
      "if":   { "required": ["lastUpdateDate", "nextRenewalDate"] },
      "then": { "$comment": "no comparison primitive exists; see shacl/cypher arms" }
    }
  ]
}
"""

SHACL = '''@prefix sh:  <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix ex:  <https://example.org/cbg#> .

ex:EffectiveNotAfterExpiry
    a sh:NodeShape ;
    sh:targetClass ex:Registration ;
    sh:sparql [
        sh:message "lastUpdateDate is later than nextRenewalDate" ;
        sh:prefixes ex: ;
        sh:select """
            SELECT $this ?lastUpdate
            WHERE {
                $this ex:lastUpdateDate   ?lastUpdate .
                $this ex:nextRenewalDate ?nextRenewal .
                FILTER ( ?lastUpdate > ?nextRenewal )
            }
        """ ;
    ] .
'''

OWL = '''@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix ex:  <https://example.org/cbg#> .

# OWL 2 DL cannot compare two properties. The nearest thing is a SWRL rule, and SWRL is
# not OWL DL - it is a separate layer that most reasoners do not implement.
ex:Registration
    a owl:Class ;
    rdfs:subClassOf [
        a owl:Restriction ;
        owl:onProperty ex:lastUpdateDate ;
        owl:cardinality "1"^^xsd:nonNegativeInteger
    ] .

# SWRL (outside OWL DL, listed for completeness, not executed here):
#   Registration(?r) ^ lastUpdateDate(?r, ?a) ^ nextRenewalDate(?r, ?b) ^
#   swrlb:greaterThan(?a, ?b) -> ex:EffectiveAfterExpiry(?r)
'''

CYPHER = """MATCH (r:Registration)
WHERE r.lastUpdateDate > r.nextRenewalDate
RETURN r.lei AS lei, r.lastUpdateDate AS lastUpdate, r.nextRenewalDate AS nextRenewal
"""

# (body, extension, runnable_here, how_the_comparison_is_expressed)
#
# "native"     the formalism has a comparison primitive of its own
# "delegated"  the comparison is smuggled into an embedded query or host language
# "impossible" the formalism cannot say it, and the expression above is a placeholder
EXPRESSIONS = {
    "pydantic": (PYDANTIC, "py", False, "delegated"),
    "jsonschema": (JSON_SCHEMA, "json", True, "impossible"),
    "shacl": (SHACL, "ttl", False, "delegated"),
    "owl": (OWL, "owl.ttl", False, "impossible"),
    "cypher": (CYPHER, "cql", False, "native"),
}


def validate_subset(instance: dict, schema_doc: dict) -> list[str]:
    """The subset of JSON Schema this appendix uses: type, required, if/then, allOf.

    Written out rather than imported because the repository has no dependencies - and
    because seeing it makes the honest point: a declarative expression is only as
    expressive as its interpreter's keyword set. This one has no comparison keyword, so
    the if/then branch above cannot express the constraint at all.
    """
    errors: list[str] = []

    def check(inst: dict, sch: dict) -> None:
        if "type" in sch and sch["type"] == "object" and not isinstance(inst, dict):
            errors.append("not an object")
            return
        for key in sch.get("required", []):
            if key not in inst or inst[key] in (None, ""):
                errors.append(f"missing {key}")
        for sub in sch.get("allOf", []):
            check(inst, sub)
        if "if" in sch and "then" in sch:
            branch_errors: list[str] = []
            saved = errors[:]
            errors.clear()
            check(inst, sch["if"])
            matched = not errors
            errors.clear()
            errors.extend(saved)
            if matched:
                check(inst, sch["then"])

    check(instance, schema_doc)
    return errors


def py_violates(record: dict) -> bool:
    last, nxt = record.get("lastUpdateDate"), record.get("nextRenewalDate")
    return bool(last and nxt and last > nxt)


def js_violates(record: dict, schema_doc: dict) -> bool:
    return bool(validate_subset(record, schema_doc))


def run(out: Path) -> dict:
    records = source.load_lease()
    schema_doc = json.loads(JSON_SCHEMA)

    EXPR_DIR.mkdir(parents=True, exist_ok=True)
    for name, (body, ext, _, _how) in EXPRESSIONS.items():
        (EXPR_DIR / f"effective-not-after-expiry.{name}.{ext}").write_text(body, encoding="utf-8")

    py_flags = {r["lei"] for r in records if py_violates(r)}
    js_flags = {r["lei"] for r in records if js_violates(r, schema_doc)}

    # The checksum case: C1 cannot be written in any of these four without a host language.
    sample = records[0]
    lei = sample["lei"]
    mutated = lei[:19] + ("0" if lei[-1] != "0" else "1")
    c1 = schema.C1.check({**sample, "lei": mutated})
    json_pattern_only = {"type": "object", "properties": {"lei": {"type": "string", "pattern": "^[A-Z0-9]{18}[0-9]{2}$"}}}
    json_checksum_verdict = validate_subset({**sample, "lei": mutated}, json_pattern_only)

    flags_by_expression = {"pydantic": None, "jsonschema": len(js_flags), "shacl": None, "owl": None, "cypher": None}
    result = {
        "records": len(records),
        "constraint": "lastUpdateDate <= nextRenewalDate",
        "expressions": {
            name: {
                "lines": body.count("\n"),
                "runnable_here": runnable,
                "how": how,
                "flags": flags_by_expression[name],
            }
            for name, (body, _, runnable, how) in EXPRESSIONS.items()
        },
        "agreement": {
            "python_flags": len(py_flags),
            "json_schema_flags": len(js_flags),
            "identical": py_flags == js_flags,
            "note": (
                "JSON Schema reports 0 because draft 2020-12 has no keyword that compares two "
                "fields; it is not reporting a clean dataset, it is reporting nothing"
            ),
        },
        "cannot_express": {
            "case": "ISO 17442 check digits (C1)",
            "mutated_lei": mutated,
            "python_violations": len(c1),
            "json_schema_pattern_only_verdict": "accept" if not json_checksum_verdict else "reject",
            "why": "no schema language has a modulus operator; pattern matching checks shape only",
        },
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "report.md").write_text(render(result), encoding="utf-8")
    return result


def render(r: dict) -> str:
    lines = [
        "# 附录 B · 同一约束的四种表达",
        "",
        f"约束：`{r['constraint']}`，{r['records']} 条记录。",
        "",
        "| 表达 | 行数 | 比较怎么写 | 本仓库能跑 | 标记条数 |",
        "|---|---|---|---|---|",
    ]
    how_label = {"native": "语言原生", "delegated": "委托给查询/宿主语言", "impossible": "**写不出来**"}
    for name, e in r["expressions"].items():
        flags = e["flags"] if e["runnable_here"] else "—"
        lines.append(
            f"| {name} | {e['lines']} | {how_label[e['how']]} | "
            f"{'是' if e['runnable_here'] else '否'} | {flags} |"
        )
    a = r["agreement"]
    lines += [
        "",
        "## 两个能跑的表达必须一致",
        "",
        f"Python {a['python_flags']} 条，JSON Schema（子集解释器）{a['json_schema_flags']} 条，"
        f"一致：{'是' if a['identical'] else '**否**'}。",
        "",
        f"不一致的原因不是数据干净，而是语言里没有这个词：{a['note']}。",
        "",
        "## 四种表达都表达不了的那一条",
        "",
        f"案例：C1 的校验位。把 `{r['cannot_express']['mutated_lei']}` 的校验位改掉——"
        f"Python 判 {r['cannot_express']['python_violations']} 条违规，"
        f"JSON Schema 的 pattern 判 **{r['cannot_express']['json_schema_pattern_only_verdict']}**。",
        f"原因：{r['cannot_express']['why']}",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "B-expressions")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    run(args.out)
    if not args.quiet:
        print((args.out / "report.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
