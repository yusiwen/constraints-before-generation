# 第 14 章 · 三库接线：租户、增量、删除传播

数据集：400 实体 / 240 别名行 / 19635 名单行

| 库 | 存了什么 | 行数 |
|---|---|---|
| relational | 记录本体（唯一事实源） | 400 实体 + 240 名字 |
| similarity | 名字副本，代替向量库 | 640 条 |
| graph | 名字→LEI 边 | 453 名字节点 / 545 边 |

租户：A 300 条、B 100 条（B = 辖区 DE）

## 租户过滤

探测名字：`100 SIDE INVESTMENT LIMITED LIABILITY COMPANY`（属租户 a 的 1NCHD9OXATJCZ2ACYD05）

| 库 | 忘记过滤时返回 | 带租户返回 |
|---|---|---|
| Relational | 1 | 0 |
| Similarity | 1 | 0 |
| Graph | 1 | 0 |

## 归一化：副本把非拉丁名字压成同一个键

- 副本条目 640，其中归一化为空串 183 条，涉及 93 个实体
- 图里空键上的边 93 条；查空串返回 93 个实体（租户 B 视角 1）

## 增量：两个改动，三个库各要动几行

- 状态变化（2138003KKUDFEUMQUR07）：relational 1 / similarity 0 / graph 0
- 改名（21380022TACOY72IBX08：`JPMorgan Global Emerging Markets Hybrid Fund (QDII)` → `JPMorgan Global Emerging Markets Hybrid Fund (QDII) HOLDING`）：relational 2 / similarity 2 / graph 2

## 删除传播

删除对象：21380052EDE2C3IEYR60（5 个名字），探测名字 `BCS Holding, Limited Liability Company`

| 做法 | 删掉的行 | 删后仍能查到 |
|---|---|---|
| 只删事实源 | 5 | {'relational': 0, 'similarity': 1, 'graph': 1}（审计行 0） |
| 三库一起删 | {'relational': 5, 'similarity': 5, 'graph': 3} 共 13 | {'relational': 0, 'similarity': 0, 'graph': 0}（审计行 1） |
| 不传播，从源重建副本 | 1177 行重索引 | 0 |

三库建起来用时 4.261 ms。
