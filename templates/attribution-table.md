# Attribution table

One row per bad sample, never per category. A table of category totals cannot be audited;
a table of samples can.

| {" | ".join(c for c, _ in ATTR_COLUMNS)} |
|{"|".join("---" for _ in ATTR_COLUMNS)}|
|  |  |  |  |  |
|  |  |  |  |  |

Column meanings:

- `sample`: stable identifier of the bad sample
- `class`: what kind of failure it is
- `attribution`: data | ontology | implementation | model
- `evidence`: the artefact that shows it: file, field, run path
- `fixed_by`: which change would have prevented it

The four attributions are deliberately not "model" and "not model": a bad answer with no
model in the loop and a bad answer the model produced are different engineering problems,
and the counts in this book (data 7 / ontology 17 / implementation 6 / model 0) only
became interpretable once those four were separated.
