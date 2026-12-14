# 第 7 章 · 候选规则的机械闸门

400 条真实记录上跑 12 条候选规则。

**准入 3 条，需人工复核 4 条，机械退回 5 条**；人工要读的从 12 条降到 7 条。

| 候选 | 陈述 | 触发 | 无法判定 | 标记 | 判定 |
|---|---|---|---|---|---|
| P1 | Every LEI is exactly 20 characters. | 0 | 0 | vacuous | reject |
| P2 | A GB legal name must contain the word FUND. | 95 | 0 | localised | needs_review |
| P3 | The next renewal date must not precede the last update date. | 168 | 0 | redundant, localised | reject |
| P4 | Legal names must not be empty. | 0 | 0 | vacuous | reject |
| P5 | A jurisdiction must match the legal-address country. | 3 | 0 | localised | needs_review |
| P6 | Records must carry a managing LOU. | 0 | 400 | undecidable | reject |
| P7 | Cyrillic names must also carry a Latin alias. | 35 | 0 | localised | needs_review |
| P8 | A GmbH must have a registered court in its name. | 65 | 0 | localised | needs_review |
| P9 | Registration status must be one of the published set. | 0 | 0 | vacuous | reject |
| P11 | Every record must carry a registration number. | 20 | 0 | — | admit |
| P12 | A record declared by the entity alone must state at least one alias. | 16 | 0 | — | admit |
| P10 | The legal form must appear in the legal name. | 91 | 0 | — | admit |

## 六种偏差各被退回几条

| 偏差 | 条数 |
|---|---|
| vacuous | 3 |
| rare | 0 |
| over_refusal | 0 |
| undecidable | 1 |
| redundant | 1 |
| localised | 5 |

## 退回理由

- **P1**: fires on no real record: it can never fail
- **P2**: every hit shares category=GENERAL: the rule is about a slice
- **P3**: hit set 0.98 identical to C5: adds sentences, not information
- **P3**: every hit shares registrationStatus=LAPSED: the rule is about a slice
- **P4**: fires on no real record: it can never fail
- **P5**: every hit shares corroborationLevel=FULLY_CORROBORATED: the rule is about a slice
- **P6**: cannot decide 400/400: the field is not there often enough
- **P7**: every hit shares jurisdiction=RU: the rule is about a slice
- **P8**: every hit shares jurisdiction=DE: the rule is about a slice
- **P9**: fires on no real record: it can never fail

> 夹具说明：these ten candidates are hand-written to look like model output; the repository has no model client, so nothing here is a model transcript
