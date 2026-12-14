# 第 2–3 章 · 五条约束的最小性与阶梯成本

真实记录 400 条，注入故障 40 条，每条只破坏一件事。

## 每一条约束的账

| 约束 | 类 | 阶梯 | 级别 | 行数 | ms/400 条 | 真实数据触发 | 抓到故障 | 其中本类 | 拿掉后静默 |
|---|---|---|---|---|---|---|---|---|---|
| C1 | type | R1 | error | 6 | 0.685 | 0 | 8 | 8 | 8 |
| C2 | cardinality | R1 | error | 6 | 0.086 | 0 | 8 | 8 | 8 |
| C3 | range | R1 | error | 12 | 0.142 | 0 | 8 | 8 | 8 |
| C4 | temporal | R2 | warn | 7 | 0.092 | 0 | 8 | 8 | 8 |
| C5 | cross-field | R2 | warn | 15 | 0.117 | 172 | 8 | 8 | 8 |

## 故障类 × 约束（每格：抓到的条数）

| 故障类 | C1 | C2 | C3 | C4 | C5 |
|---|---|---|---|---|---|
| type | 8 | 0 | 0 | 0 | 0 |
| cardinality | 0 | 8 | 0 | 0 | 0 |
| range | 0 | 0 | 8 | 0 | 0 |
| temporal | 0 | 0 | 0 | 8 | 0 |
| cross-field | 0 | 0 | 0 | 0 | 8 |

## 阶梯

| 阶梯 | 能看到什么 | 约束 | 行数 | ms/400 条 | 真实数据触发 | 抓到故障 | 状态 |
|---|---|---|---|---|---|---|---|
| R1 | one field | C1, C2, C3 | 24 | 0.913 | 0 | 24 | 已实现:  |
| R2 | two fields, one row | C4, C5 | 22 | 0.209 | 172 | 16 | 已实现:  |
| R3 | two rows (identity) | — | 0 | — | — | — | 未实现: measured in chapter 8 (entity_eval: 239 positives, precision/recall per arm) |
| R4 | two versions of a row | — | 0 | — | — | — | 未实现: not implemented: no version-level check exists in this repository |

## 结论
- no constraint duplicates another's coverage
- every fault is caught by exactly one constraint
