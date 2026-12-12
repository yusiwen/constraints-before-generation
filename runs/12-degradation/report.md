# Chapter 12 · 四种降级策略的代价

真实记录 400 条，违约 172 条（全部是 warn）；注入故障 40 条，其中 24 条是 error 级。

## Errors: 24 injected faults, warning path fixed at `mark_uncertain`

| error strategy | refused | dropped | flagged | accepted silently |
|---|---|---|---|---|
| `accept` | 0 | 0 | 16 | 24 |
| `mark_uncertain` | 0 | 24 | 16 | 0 |
| `drop` | 0 | 24 | 16 | 0 |
| `refuse` | 24 | 0 | 16 | 0 |

## Warnings: 172 real rows, error path fixed at `refuse`

| warning strategy | admitted clean | admitted flagged | refused | dropped |
|---|---|---|---|---|
| `accept` | 400 | 0 | 0 | 0 |
| `mark_uncertain` | 228 | 172 | 0 | 0 |
| `drop` | 228 | 0 | 0 | 172 |
| `refuse` | 228 | 0 | 172 | 0 |

`accept` on warnings puts all 400 rows in the store with nothing marking
the 172 disputed ones; `drop` removes the same 172 and leaves no trace.
