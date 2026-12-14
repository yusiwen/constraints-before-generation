<!-- status: draft -->

# 附录 B　同一约束的四种表达

> **论点**：把「生效日不晚于到期日」写成 OWL、SHACL、Pydantic、属性图四种表达，对比各自能表达与不能表达的部分。
>
> **本附录交付**：五份表达文件（`expressions/` 下，含 JSON Schema 作为第五种对照）+ 一张差异表，其中两条结论是跑出来的，不是论证出来的

## 约束本身

「生效日不晚于到期日」。在这批数据上它落到两个字段：`lastUpdateDate ≤ nextRenewalDate`。

这条规则在 400 条记录里被违反 **168 次**——正是第 19 章拿来做反面教材的那批「续期日早于更新日」的记录。它对不对不重要，本附录要比的是**表达**，而一个能触发 168 次的约束，比一个从不触发的约束更能暴露表达之间的差别。

表达已生成在仓库里：

```
expressions/effective-not-after-expiry.pydantic.py
expressions/effective-not-after-expiry.jsonschema.json
expressions/effective-not-after-expiry.shacl.ttl
expressions/effective-not-after-expiry.owl.owl.ttl
expressions/effective-not-after-expiry.cypher.cql
```

## 差异表（实测）

| 表达 | 行数 | 比较怎么写 | 本仓库能跑 | 标记条数 |
|---|---|---|---|---|
| Pydantic | 15 | 委托给宿主语言（Python 代码） | 否 | — |
| JSON Schema | 15 | **写不出来** | 是 | **0** |
| SHACL | 19 | 委托给 SPARQL（`sh:sparql`） | 否 | — |
| OWL | 18 | **写不出来**（只有 SWRL 能，而 SWRL 不是 OWL DL） | 否 | — |
| 属性图（Cypher） | 3 | 语言原生（`WHERE`） | 否 | — |

「能跑」只有 JSON Schema 一列是「是」——因为第 5 章那条约束（`dependencies = []`），pydantic、rdflib、图引擎都不在这个仓库里。所以本附录为 JSON Schema 写了一个**子集解释器**，四十行，只支持这份 schema 用到的关键词。**一个「声明式」的表达，背后总得有人写解释器**——这本身就是结论之一。

## 核心实测：JSON Schema 报 0，Python 报 168

同一批数据，同一条约束：Python 判 **168 条违反**，JSON Schema 判 **0 条**。

这个 0 特别容易被读错：它看起来像「数据很干净」，实际是「**这个语言里没有那个词**」。JSON Schema（draft 2020-12）没有任何关键词可以比较两个字段的大小——`exclusiveMinimum` 比的是字段与常量，不是字段与字段。这份 schema 里 `then` 分支只有一个 `$comment`：

```json
"allOf": [
  {
    "if":   { "required": ["lastUpdateDate", "nextRenewalDate"] },
    "then": { "$comment": "no comparison primitive exists; see shacl/cypher arms" }
  }
]
```

**这不是写得不好，是它写不出来。** 十五行 schema 里，有四行是在为一件语言做不到的事留位置。

这是本附录最值钱的一条：**「声明式」不等于「能表达你的约束」。** 结构语言擅长说「这个字段必须存在、必须是这个类型、必须匹配这个正则」；一旦约束需要**跨字段比较**或者**算一个校验和**，它就只能退回宿主语言。

## SHACL 的选择：委托

SHACL 有位置写比较，但写法是**把比较塞进一个 SPARQL 查询**：

```turtle
sh:sparql [
    sh:select """
        SELECT $this ?lastUpdate
        WHERE {
            $this ex:lastUpdateDate   ?lastUpdate .
            $this ex:nextRenewalDate ?nextRenewal .
            FILTER ( ?lastUpdate > ?nextRenewal )
        }
    """ ;
] .
```

对比原生的单值约束（`sh:minInclusive` 之类），这份形状的行数多了五倍，多出来的部分全是「把语言 A 的约束翻译成语言 B 的查询」。**委托的代价是两份真相**：形状描述一部分，查询描述另一部分，而它们可以互相矛盾。

这条在本仓库**没有运行**（需要 rdflib + pyshacl）。表里它的「标记条数」是空的，不是 0——这两件事在账本里不同（第 15 章的「声明」标签）。

## OWL：连委托的位置都没有

OWL 2 DL 也写不出这条约束。它能对单个属性取值加数据范围（`xsd` facet），但**没有跨属性比较**的构造。最接近的是 SWRL 规则：

```
Registration(?r) ^ lastUpdateDate(?r, ?a) ^ nextRenewalDate(?r, ?b) ^
swrlb:greaterThan(?a, ?b) -> ex:EffectiveAfterExpiry(?r)
```

而 SWRL 不是 OWL DL，多数推理器不实现它。所以 `expressions/effective-not-after-expiry.owl.owl.ttl` 里那一份是**结构声明**（类别、基数）加一条注释掉的 SWRL 规则——它诚实地表明了「OWL 在这里说不出来」。

把 OWL 与 JSON Schema 放在一起看很有意思：两个都号称「本体/模式语言」，两个都写不出跨字段比较。**这说明「能表达约束」与「是不是本体语言」没有关系**，只与「有没有一个能比较的执行者」有关系。

## 属性图：比较在查询里，不在模型里

Cypher 三行：

```cypher
MATCH (r:Registration)
WHERE r.lastUpdateDate > r.nextRenewalDate
RETURN r.lei AS lei, r.lastUpdateDate AS lastUpdate, r.nextRenewalDate AS nextRenewal
```

最短，也最能说明问题：**比较是查询语言的，不是图模型的。** 属性图本身（节点、边、属性）没有「约束」这个构造；约束写在 `WHERE` 里，意味着它只在有人跑这条查询时生效——没有入库校验，没有拒绝，只有一份报告。

这也解释了第 9 章那个结论为什么成立：图的贡献是**把路径写出来**，不是「把规则钉住」。要钉住规则，得靠 Cypher 之外的东西（约束声明、触发器、或应用层）。

## 第二种表达不了的：校验位

第二个实测更干脆。第 2 章那条 C1 要求 LEI 的两位校验位正确。把 `08J21IH6Q4W00ZCQXZ23` 的最后一位改掉：

- Python 的 C1：**1 条违规**（校验和算错）；
- JSON Schema 的 `pattern: "^[A-Z0-9]{18}[0-9]{2}$"`：**accept**。

正则只能验形状，模运算要到宿主语言里做。五种表达里能算校验和的只有 Pydantic——而它因此也就不再是「声明式」的了。

## 差异表要读的不是行数，是谁在执行

五份表达的行数差别不大（3 到 19 行），真正拉开差距的是**谁在执行这条约束**：

| 表达 | 谁执行 | 什么时候发现违规 |
|---|---|---|
| Pydantic | Python 解释器（你的代码） | 构造对象时抛异常 |
| JSON Schema | 一个校验器（本附录写的四十行） | 校验时；**跨字段比较要靠校验器自己加** |
| SHACL | SHACL 引擎 + SPARQL 引擎 | 校验时；两套语义要对齐 |
| OWL | 推理器（且要支持 SWRL） | 推理时；**多数推理器不实现** |
| 属性图 | 图引擎（只在查询时） | 查询时；**入库时不挡** |

三条结论：

1. **越「声明式」的表达，越依赖解释器**，而解释器支持的子集决定了你能说什么。
2. **跨字段比较与校验和是分水岭**：能表达它们的，都是把比较委托出去的表达。
3. **「什么时候发现」比「能不能表达」更重要**：属性图能表达这条约束，但它只在查询时生效——这正是第 12 章那张 16 格矩阵的出发点。

## 结论：选表达就是选两个东西

**一，选谁执行比较。** 宿主语言（Pydantic）、校验器（JSON Schema）、查询引擎（SPARQL / Cypher）、推理器（OWL）。四者的差别不在语法糖，在**错误发生时你手上有什么**：宿主语言给你异常与栈，校验器给你一条错误路径，查询引擎给你一份报告，推理器给你一个新事实。

**二，选错误什么时候暴露。** 入库时、校验时、查询时，三个时刻对应三种成本。本书的立场（第 6 章）是越早越好，而最晚的那个时刻——查询时——正是「属性图约束」的位置。

至于「哪一种最好」，本附录不给答案，因为答案取决于你的错误容忍度与已有的执行环境。**它给的是那五份可以拿去改的文件，和一张标明「这一格写不出来」的表。**

## 自己跑一遍

```bash
python3 -m cbg.expressions --out runs/B-expressions   # writes five expressions and the difference table
```

产物：`expressions/` 下五个文件、`runs/B-expressions/metrics.json`、`runs/B-expressions/report.md`。JSON Schema 那一臂用本附录的子集解释器执行，其余四臂在本仓库中**不执行**，表里留空而不是填 0。

## 练习

**一、判断。** 你的团队想用 JSON Schema 描述一份合同的约束：「签署日不得晚于生效日」「金额必须等于明细之和」。这两条里哪一条 JSON Schema 能表达，哪一条不能？如果不能，你会把这条约束放在哪一层，为什么？

**二、动手。** 把 `expressions/effective-not-after-expiry.jsonschema.json` 改成用 `$data` 相对引用（一个提案，不是标准）。然后用本附录的 `validate_subset` 跑一遍，记录它是报错、忽略、还是静默放过。再回答：**一个不被解释器实现的提案，与一个写不出来，对使用者来说有区别吗？**
