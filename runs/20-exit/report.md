# 第 20 章 · 退出清单与迁移清单（本仓库实测）

## 六个信号

| 信号 | 值 | 阈值 | 方向 | 标签 |
|---|---|---|---|---|
| `silent_without_ontology` | 1.0 | 0.1 | below_fires | judgement value |
| `violation_rate` | 0.43 | 0.6 | above_fires | judgement value |
| `review_load_per_1000` | 430.0 | 500.0 | above_fires | judgement value |
| `drift_per_day` | 0.0025 | 0.01 | above_fires | judgement value |
| `builder_acceptance` | 0.25 | 0.1 | below_fires | judgement value |
| `cost_ms_per_1000` | 2.37 | — | none | measured |

## 判定

- keep: no exit trigger is met at the declared thresholds

## 阈值挪到哪里结论会翻

| 信号 | 翻转点 | 从 | 到 |
|---|---|---|---|
| `violation_rate` | 0.45 | violation_rate -> shrink the scope: the constraint describes the data | ok |
| `review_load_per_1000` | 450.0 | review_load_per_1000 -> shrink the scope: the review queue is the bottleneck | ok |
| `drift_per_day` | 0.003 | drift_per_day -> migrate the data source before touching the ontology | ok |
| `builder_acceptance` | 0.26 | ok | builder_acceptance -> drop the model stage: keep the mechanical gates |

## 迁移清单：哪些带着走

5021 行代码里，288 行提到本领域字段，2966 行（59.1%）与本领域无关。

| 模块 | 行数 | 领域行 | 判定 |
|---|---|---|---|
| `__init__.py` | 6 | 0 | generic |
| `antipatterns.py` | 233 | 8 | generic |
| `attribution.py` | 126 | 0 | generic |
| `builder_gate.py` | 259 | 18 | domain-bound |
| `cost.py` | 221 | 1 | generic |
| `degradation.py` | 127 | 0 | generic |
| `drift.py` | 207 | 17 | domain-bound |
| `entity_eval.py` | 229 | 21 | domain-bound |
| `evallint.py` | 291 | 0 | generic |
| `exit_criteria.py` | 242 | 10 | generic |
| `experiments.py` | 137 | 5 | generic |
| `expressions.py` | 233 | 24 | domain-bound |
| `extract.py` | 54 | 9 | domain-bound |
| `extraction.py` | 226 | 9 | generic |
| `graph_query.py` | 262 | 33 | domain-bound |
| `insertion.py` | 168 | 6 | generic |
| `ledger.py` | 175 | 1 | generic |
| `lei.py` | 84 | 8 | domain-bound |
| `minimal.py` | 214 | 0 | generic |
| `operations.py` | 273 | 12 | generic |
| `pipeline.py` | 80 | 2 | generic |
| `run.py` | 139 | 2 | generic |
| `schema.py` | 103 | 10 | domain-bound |
| `standards.py` | 258 | 10 | generic |
| `store.py` | 77 | 15 | domain-bound |
| `validate.py` | 50 | 0 | generic |
| `wiring.py` | 346 | 54 | domain-bound |
| `workshop.py` | 201 | 13 | domain-bound |
