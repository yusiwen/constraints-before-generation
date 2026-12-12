# 案例数据 · supplier master data + sanctions listing

批次 0 的底座就建在这两个来源上。这一页是数据说明：**它从哪来、能拿它说什么、不能说什么**。

## 一、来源与许可

| 来源 | 内容 | 许可 | 出处（原始声明） |
|---|---|---|---|
| GLEIF · LEI 参考数据 | 400 条法人记录：法定名、别名、地址、管辖地、法律形式、注册状态、四个日期 | **CC0 1.0** | LEI Data Terms of Use §II.3：「The data available through the Access Service are provided under the CC0 licence」；[gleif.org/en/meta/lei-data-terms-of-use](https://www.gleif.org/en/meta/lei-data-terms-of-use) |
| OFAC · SDN 名单 | 19,635 条被制裁个人与实体的名称、类型、制裁项目 | 美国政府作品，公有领域 | `sanctionslistservice.ofac.treas.gov` 的 SDN.CSV 导出 |

两条与许可有关的纪律：

- **只经 Access Service 取数**。GLEIF 的使用条款要求通过它提供的 API／下载取数，不许绕过服务直接抓仓库。`scripts/fetch-case.py` 走的是公开 API，没有做任何规避。
- **不得暗示 GLEIF 背书**。使用条款禁止让人以为本产品由 GLEIF 提供或认可，所以书里写「LEI 数据，CC0，来自 GLEIF」，不写「GLEIF 认证」。

数据已随仓库提交，读者不需要联网就能复算全书数字。重新取数是换一个快照（manifest 里的 `gleifGoldenCopyPublishDate` 会变），不是「漂移」。

## 二、抽样方式，以及为什么换了两次

第一版取的是 API 第一页 400 条美国基金。结果：**跨源同名命中 0 条**，别名几乎全是 `FIDELITY ADVISOR SERIES I - ...` 这种同构串，案例最有意思的一半直接空转。

现版本按四个司法辖区各取 100 条，选它们是因为各自压住一类难处：

| 辖区 | 压住的东西 |
|---|---|
| CN | 中文法定名与拉丁转写并存 |
| DE | GmbH / AG 后缀，名字常与英文常用词同形 |
| GB | 伞形基金与子基金共享前缀 |
| RU | 全西里尔名称，任何只认拉丁字母的比对在这里静默返回空 |

**这版命中了 12 条跨源同名，其中 11 条只能靠别名连上。** 这就是第 1 章和第 8 章要量化的东西。

局限要写清：400 条是按 LEI 排序后每国第一页，不是随机抽样，也不是全量。书里所有结论都限定在「这 400 条」上，不外推到 LEI 全库。

## 三、字段与丢弃

保留：`lei`、`legalName`、`legalNameLang`、`otherNames[]`（含 type 与 lang）、`legalAddress`、`headquartersAddress`、`jurisdiction`、`category`、`legalForm`、`registeredAs`、`entityStatus`、`creationDate`、`initialRegistrationDate`、`lastUpdateDate`、`nextRenewalDate`、`registrationStatus`、`corroborationLevel`、`conformityFlag`。

丢弃：BIC/MIC/OCID/QCC/GEM 等交叉引用号、`transliteratedOtherNames`、`otherAddresses`、`eventGroups`、`successorEntity`；OFAC 侧的地址、国家与日期列。丢弃理由写在 `manifest.json` 的 `fieldsDropped` 里——**书里引用的字段必须和附录 D 列出的字段逐个对得上**，多出来的字段会让人无法复算。

## 四、可复算的数字

```bash
python3 scripts/case-stats.py
```

```
records 400  listings 19635  distinct listing names 19562
by country {'CN': 100, 'DE': 100, 'GB': 100, 'RU': 100}
registration LAPSED 172  by country {'CN': 33, 'DE': 20, 'GB': 44, 'RU': 75}
conformity NON_CONFORMING 182 (lapsed 172, not lapsed 10, lapsed-but-conforming 0)
nextRenewalDate < lastUpdateDate 168
records with aliases 118 (240 rows); non-ASCII legal names 202
empty after normalisation 91 (of which with an alias 81)
cross-source matches 12 (via alias 11, via legal name 1)
corroboration {'ENTITY_SUPPLIED_ONLY': 22, 'FULLY_CORROBORATED': 259, 'PARTIALLY_CORROBORATED': 119}
category {'FUND': 7, 'GENERAL': 391, 'INTERNATIONAL_ORGANIZATION': 1, 'SOLE_PROPRIETOR': 1}
```

五个值得单独记住的数：

1. **172/400 注册状态过期**，四个辖区从 20% 到 75% 不等——同一份「权威」数据里，质量随辖区变化比多数人预期的大。
2. **182 条 NON_CONFORMING ⊇ 172 条 LAPSED**，且没有一条「lapsed 但 conforming」。说明源自带的合规标志在语义上覆盖了「未续期」，我们的 C5 约束在这批数据上**没有新增信息**。
3. **91/400 的名字归一化后是空串**（81 条靠别名救回）。这是假阴性的教科书来源。
4. **12 条跨源命中，11 条靠别名**。只匹配法定名称的基线会漏掉 92%。
5. **168 条 `nextRenewalDate < lastUpdateDate`**——这不是错误，是「过期未续」的事实。把它写成 error 会判死 42% 的合法记录。

## 五、这份数据不能证明什么

- **不能**证明我们或任何人的合规状态。OFAC 命中是名称匹配的结果，不是认定；GLEIF 记录也不是工商登记本身。
- **不能**代表 LEI 全库（抽样方式见第二节）。
- **不能**用来评估实体解析的准确率——跨源没有真值标注。第 8 章的评测集要另建，且必须说明它是不是半合成的。
- **没有处罚字段**。GLEIF 不含制裁、诉讼、行政处罚；OFAC 只是名单。案例里任何「处罚」的说法都必须是这两者之一，不能含糊成「不良记录」。

## 六、卫生

```bash
python3 scripts/fetch-case.py --check     # 提交的文件与 manifest 的 sha256 是否一致
python3 scripts/build-bad-samples.py --check   # 30 条坏样本的断言是否仍然成立
```

两条都进 `scripts/verify.sh`。数据一旦刷新，样本断言就会红——这是设计，不是麻烦。
