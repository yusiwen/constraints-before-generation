# 第 18 章 · 线上运营：补丁评审与坏样本分流

语料：400 条真实记录 / 19635 条名单行 / 40 条注入故障
基线（C1–C5，policy refuse+mark_uncertain）：准入 400、拒绝 0

| 补丁 | 新增命中 | 新增误伤 | 标出率 | 缺字段 | 结论 |
|---|---|---|---|---|---|
| P1-renewal-order | 0 | 168 | 42.00% | regression_diff | needs_review: a person decides, the numbers only bound the cost |
| P2-jurisdiction-iso | 0 | 2 | 0.50% | regression_diff | reject: no fault caught and nothing to gain |
| P3-empty-alias-key | 0 | 78 | 19.50% | — | needs_review: a person decides, the numbers only bound the cost |
| P4-alias-length | 0 | 0 | 0.00% | author, rationale, span, regression_diff | reject: no fault caught and nothing to gain |
| P5-lapsed-active | 0 | 172 | 43.00% | author, span, regression_diff | needs_review: a person decides, the numbers only bound the cost |
| P6-creation-after-update | 0 | 0 | 0.00% | author, rationale, span, regression_diff | reject: no fault caught and nothing to gain |

数值结论：accept 0 / needs_review 3 / reject 3；证据门未过 5

## 坏样本分流（真实异常，不是注入故障）

| 形状 | 条数 | 已拒绝 | 准入但标记 | 准入且干净 | 归类 |
|---|---|---|---|---|---|
| renewal_before_update | 168 | 0 | 168 | 0 | flagged_by_other |
| alias_normalises_empty | 78 | 0 | 53 | 25 | mixed |
| lapsed_but_active | 172 | 0 | 172 | 0 | flagged_by_other |
| jurisdiction_outside_iso | 2 | 0 | 1 | 1 | mixed |

合计 420 个样本形状 / 覆盖 197 条不重复记录（同一记录可属多种形状）：已拒绝 0 / 准入但标记 394 / 准入且干净 26
