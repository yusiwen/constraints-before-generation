# Evaluation table

One row per arm. The rule that matters: **every rate names its denominator**, and the
denominators of different arms are never pooled unless a row says so explicitly.

| {" | ".join(c for c, _ in EVAL_COLUMNS)} |
|{"|".join("---" for _ in EVAL_COLUMNS)}|
|  |  |  |  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |  |  |  |

Column meanings:

- `arm`: the one thing that differs from the other rows
- `denominator`: the population this row is a rate of; write the noun, not just the number
- `records`: how many rows entered the pipeline in this arm
- `admitted`: passed with no violation
- `uncertain`: passed but flagged
- `refused`: blocked
- `dropped`: removed before judgement
- `silent`: wrong and admitted; the number the whole book is about
- `rate`: silent / denominator, as a percentage
