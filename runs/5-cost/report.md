# 第 5 章 · 本体的成本结构

400 条真实记录，40 条注入故障。左半是可测的，右半是声明为未测的。

## 可测的一半

| 项 | 数值 |
|---|---|
| 约束函数总行数 | 46 行 |
| 仓库代码总行数（cbg/） | 2511 行 |
| 声明占比 | 1.8% |
| 评估代码占比 | 60.7% |
| 跑一遍 400 条 | 0.926 ms（2.31 µs/条） |
| 外推 10 万条 | 231.0 ms |
| 本体字节 : 数据字节 | 1:958（6176 B : 5918997 B） |

### 变更一个约束要碰多少地方

| 约束 | 定义行数 | 被引用文件数 | 被引用次数 | 引用/定义 |
|---|---|---|---|---|
| C1 | 6 | 9 | 20 | 3.3× |
| C2 | 6 | 8 | 21 | 3.5× |
| C3 | 12 | 9 | 23 | 1.9× |
| C4 | 7 | 6 | 15 | 2.1× |
| C5 | 15 | 10 | 41 | 2.7× |

## 三种轻量替代，各自的上限

| 替代 | 能表达 | 抓到 40 条里的 | 真实数据标记 | 丢掉哪几类 |
|---|---|---|---|---|
| db_only | C2, C3 | 16 | 0 | cross-field, temporal, type |
| json_schema | C2, C3 | 16 | 0 | cross-field, temporal, type |
| sampled_5pct | 人工看 20 条 | — | 发现 10/172 条（5.8%） | 抽样看不到的部分 |

## 声明为未测的部分

- expert hours to author the ontology (no time log exists in this repository)
- coordination cost per change (no issue history: the repository has no tracker)
- annotation hours (the annotation round was prepared and never run - see annotation/README.md)
