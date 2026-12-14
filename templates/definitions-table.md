# Definitions table

Every other table's numbers are only comparable if these rows exist. A metric with no
denominator is a rumour; a metric with no label cannot be audited.

| {" | ".join(c for c, _ in DEF_COLUMNS)} |
|{"|".join("---" for _ in DEF_COLUMNS)}|
|  |  |  |  |  |

Column meanings:

- `metric`: the name used in every other table
- `definition`: what it is a ratio of, written out
- `denominator`: the population, as a noun and a number
- `label`: measured | derived | declared
- `source`: the artefact under runs/, or why it is declared
