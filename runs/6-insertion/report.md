# 第 6 章 · 三个插入点各自能挡住什么

400 条真实记录，40 条注入故障，同一批数据过三种机制。

| 插入点 | 机制 | 抓到 40 条里的 | 真实数据标记 | 漏掉哪几类 | 可测 |
|---|---|---|---|---|---|
| prompt_only | none - an instruction is not an enforcement mechanism | 0 | 0 | cardinality, cross-field, range, temporal, type | 否（见下） |
| decoding | shape and closed sets on the string form | 24 | 0 | cross-field, temporal | 是 |
| post_validation | the five constraints in schema.py | 40 | 172 | — | 是 |

## 第二层不是第二个校验器，是一个计数器

换成一个会丢记录的抽取格式之后：进来 400 条，到达 391 条，少了 9 条。

- 后置校验的标记数从 172 掉到 166，而它**什么都没发现**（丢掉的 9 条里有 6 条本来带违规）
- 计数器发现 9 条

校验器只能看到到达的东西；计数器看的是到达量本身。两层缺一层，另一层都会安静地失效。
