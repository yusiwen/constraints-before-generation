# 附录 B · 同一约束的四种表达

约束：`lastUpdateDate <= nextRenewalDate`，400 条记录。

| 表达 | 行数 | 比较怎么写 | 本仓库能跑 | 标记条数 |
|---|---|---|---|---|
| pydantic | 15 | 委托给查询/宿主语言 | 否 | — |
| jsonschema | 15 | **写不出来** | 是 | 0 |
| shacl | 19 | 委托给查询/宿主语言 | 否 | — |
| owl | 18 | **写不出来** | 否 | — |
| cypher | 3 | 语言原生 | 否 | — |

## 两个能跑的表达必须一致

Python 168 条，JSON Schema（子集解释器）0 条，一致：**否**。

不一致的原因不是数据干净，而是语言里没有这个词：JSON Schema reports 0 because draft 2020-12 has no keyword that compares two fields; it is not reporting a clean dataset, it is reporting nothing。

## 四种表达都表达不了的那一条

案例：C1 的校验位。把 `08J21IH6Q4W00ZCQXZ20` 的校验位改掉——Python 判 1 条违规，JSON Schema 的 pattern 判 **accept**。
原因：no schema language has a modulus operator; pattern matching checks shape only
