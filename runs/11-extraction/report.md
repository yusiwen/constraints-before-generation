# 第 11 章 · 抽取流水线的结构性损失

400 条记录，两个格式，同一个规则抽取器。仓库里没有模型客户端，所以这些是流水线的**结构性**损失，不含模型的随机损失。

| 格式 | 记录级准确率 | 字段级准确率 | 错值但通过校验 | 去掉 C3 后仍通过 |
|---|---|---|---|---|
| labelled_pipe | 1.0 | 1.0 | 0 | 0 |
| csv_unquoted | 0.9775 | 0.9812 | 0 | 9 |

## csv_unquoted 错在哪些字段

| 字段 | 错条数 |
|---|---|
| entityStatus | 9 |
| jurisdiction | 9 |
| legalName | 9 |
| nextRenewalDate | 9 |
| registrationStatus | 9 |

## 溯源与 unknown

- span 校验：2400 / 2400 = **1.0**（带标签格式，逐值回读文档比对）
- 缺失值：0 条记录至少有一个字段为空；空的分布见下

| 字段 | 空值条数 |
|---|---|

## 法定名里的分隔符

| 字符 | 出现条数 |
|---|---|
| comma | 9 |
| quote | 94 |

## 错值但通过校验的例子

- `08J21IH6Q4W00ZCQXZ23`: legalName: 'GE HANGWEI MEDICAL SYSTEMS CO., LTD.' → 'GE HANGWEI MEDICAL SYSTEMS CO.'; jurisdiction: 'CN' → ' LTD.'; entityStatus: 'ACTIVE' → 'CN'; registrationStatus: 'ISSUED' → 'ACTIVE'; nextRenewalDate: '2027-06-04T00:00:00Z' → 'ISSUED'
- `2138003KKUDFEUMQUR07`: legalName: 'TAI AN TANG GROUP CO., LTD.' → 'TAI AN TANG GROUP CO.'; jurisdiction: 'CN' → ' LTD.'; entityStatus: 'ACTIVE' → 'CN'; registrationStatus: 'LAPSED' → 'ACTIVE'; nextRenewalDate: '2023-07-25T00:00:00Z' → 'LAPSED'
- `2138009LJ1G7UVBE4H66`: legalName: 'GRAND RESOURCE GROUP CO., LTD' → 'GRAND RESOURCE GROUP CO.'; jurisdiction: 'CN' → ' LTD'; entityStatus: 'ACTIVE' → 'CN'; registrationStatus: 'LAPSED' → 'ACTIVE'; nextRenewalDate: '2018-11-23T00:00:00Z' → 'LAPSED'
