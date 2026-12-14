# Degradation matrix

The grid that answers "what happens when a violation is found" - one row per policy pair,
two populations side by side, because a single silent count over both is how a chapter
reports 91% and means nothing.

| {" | ".join(c for c, _ in MATRIX_COLUMNS)} |
|{"|".join("---" for _ in MATRIX_COLUMNS)}|
|  |  |  |  |  |

Column meanings:

- `on_error`: policy for error-level violations: refuse | drop | mark_uncertain | accept
- `on_warn`: policy for warning-level violations
- `faults_silent`: wrong and admitted on the 40 injected faults
- `real_silent`: wrong and admitted on the 400 real records
- `note`: what this cell buys and what it costs
