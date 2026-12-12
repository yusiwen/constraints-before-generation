# Chapter 17 · 失败归因

样本 30 条，按归因分布：data 7、ontology 17、implementation 6、model 0

| 归因 | 条数 | 判定依据 |
|---|---|---|
| `data` | 7 | the record is like this in the source; handling it as an error would damage legal records. The system was right or the data cannot be right. |
| `ontology` | 17 | the contract does not represent a distinction the case needs (alias kind, fund level, name period, verification level). |
| `implementation` | 6 | the contract is right and the code does not honour it: normaliser, checksum, cardinality, flag handling. |
| `model` | 0 | an LLM stage produced an output the contract cannot constrain or verify. Requires a measured model stage to attribute anything here. |

## 按章节分布

| 归因 | 触及的章 |
|---|---|
| `data` | 1:5、8:1、12:2、14:1、16:1、17:4 |
| `implementation` | 1:1、2:1、6:1、8:2、12:4、16:2、17:1 |
| `ontology` | 1:8、2:2、3:1、8:14、9:1、12:1、13:1、14:1、16:4、17:1 |

**模型一类为 0，不是结论而是缺口**：本轮装置里没有模型阶段。
