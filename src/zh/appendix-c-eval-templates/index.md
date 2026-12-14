<!-- status: draft -->

# 附录 C　评测表与归因表模板

> **论点**：第 16、17 章用到的表格模板，可以直接复制进项目仓库——但真正管用的是随表一起给出的检查器。
>
> **本附录交付**：四份模板（`templates/`）+ 一个能对填好的表做机械检查的 linter，以及三张故意弄坏的表被抓住的证据

## 只有表头的模板是建议，带 linter 的模板才是规矩

一份模板如果只有列名，它给出的只是「建议你怎么写」。一份配了检查器的模板给出的是「写完之后必须满足什么，别人才肯读」。

本附录的两份主模板来自这本书**真正填过的表**（第 12 章那个策略网格、第 17 章那 30 条坏样本），所以列不是猜出来的，是「不够用的列在填的过程中自己暴露了」之后定下来的。

四份模板都生成在 `templates/` 下：

| 文件 | 用途 | 来自哪一章 |
|---|---|---|
| `eval-table.md` | 一个 arm 一行，两个分母并排 | 第 16 章 |
| `attribution-table.md` | 一条坏样本一行，带证据 | 第 17 章 |
| `definitions-table.md` | 口径表：每个指标的分母与标签 | 第 15 章 |
| `degradation-matrix.md` | 策略 × 违规级别的网格 | 第 12 章 |

## 检查器守的四件事，每件都对应一个真实的错

```text
sum           admitted + uncertain + refused + dropped == records
rate          every percentage equals its own counts, within half a point
denominator   every row says whose rate it is
evidence      every attribution row carries its evidence
```

这四条不是从方法论抄的，是这本书写歪过、或者差点发出去的四种错：

- **sum**：一行里的数加不起来，说明有人手改过。本仓库现在的 32 行（4×4 策略 × 2 个分母）全部加得起来——这不是巧合，是 linter 逼出来的。
- **rate**：`43%` 与 `172/400` 之间差了 0.05 个百分点看不出来，差 5 个百分点就是一次「发现」。第 19 章那两个分母（40/40 与 0/400）就是这一条的来源。
- **denominator**：「91%」这个数在本书第 16 章差点被写出来——它是把注入故障（40 条）与真实数据（400 条）混在一起算的，两个分母都不是它。
- **evidence**：归因不带证据就是带了个列名的猜测。第 17 章那 30 条样本每一条都写清 `evidence`（哪个文件、哪个字段）与 `verify`（用什么命令复算）。

## 实测：真表通过，假表被抓

本仓库的真表跑一遍：

```text
eval table:        32 rows, 1 problem(s)
attribution table: 30 rows, 0 problems, {'data': 7, 'ontology': 17, 'implementation': 6, 'model': 0}
definitions table:  3 rows, 0 problems
```

那一条不是失败，是警告，而且它值得单列：

```
warning: rows carry 2 denominators (faults, real) over 32 arms that re-judge
the same records; pooling them would report 5440/7040 = 77.3%, which is a
rate of neither population
```

77.3% 这个数没有任何意义，而它可以被算出来——**这就是「能算」与「该报」之间的差别**，也是这一条检查存在的理由：让会犯错的那个动作（把不同分母加起来）在机器上显形。

三张故意弄坏的表，每张都被对应的检查抓住：

| 弄坏的方式 | 检查器说了什么 |
|---|---|
| 某行 `refused` +1 | `sum: row 1 (accept/accept on faults) counts add to 41, records says 40` |
| 某个 `rate` +7 个百分点 | `rate: row 1 (accept/accept on faults) says 107.0%, its counts say 100.00%` |
| 抹掉一条 `evidence` | `evidence: row 1 (A-RU) has no evidence` |

**这三条是本附录最值得抄走的部分**：不是「我有模板」，而是「我演示了模板会拦住什么」。

## 检查器本身

四条检查里最核心的是评测表这一条：

<!-- code: cbg/evallint.py#lint_eval -->
```python
def lint_eval(rows: list[dict]) -> list[str]:
    """Four checks, each one a mistake this book has made or nearly published."""
    problems: list[str] = []
    for i, r in enumerate(rows):
        label = f"row {i + 1} ({r.get('arm', '?')})"
        parts = ("admitted", "uncertain", "refused", "dropped")
        total = sum(int(r.get(c, 0) or 0) for c in parts)
        if total != int(r.get("records", 0) or 0):
            problems.append(f"sum: {label} counts add to {total}, records says {r.get('records')}")
        denom = int(r.get("denominator") or 0) if isinstance(r.get("denominator"), int) else None
        if not r.get("denominator"):
            problems.append(f"denominator: {label} does not say what its rate is a rate of")
        elif denom is not None and denom != int(r.get("records", 0) or 0):
            problems.append(f"denominator: {label} denominator {denom} != records {r.get('records')}")
        elif not isinstance(r.get("denominator"), int) and not str(r.get("denominator", "")).strip():
            problems.append(f"denominator: {label} is empty")
        rate = r.get("rate")
        if rate is not None:
            records = int(r.get("records", 0) or 0)
            expected = (int(r.get("silent", 0) or 0) / records * 100) if records else None
            if expected is None:
                problems.append(f"rate: {label} has a rate but no records")
            elif abs(float(rate) - expected) > 0.5:
                problems.append(f"rate: {label} says {rate}%, its counts say {expected:.2f}%")
    denominators = {str(r.get("denominator")) for r in rows if r.get("denominator")}
    if len(denominators) > 1:
        pooled = sum(int(r.get("silent", 0) or 0) for r in rows)
        total = sum(int(r.get("records", 0) or 0) for r in rows)
        # Not a lint failure: a legal table. It is a warning because the book's 91% mistake
        # was exactly this sum, computed over two populations and reported as one rate.
        problems.append(
            f"warning: rows carry {len(denominators)} denominators ({', '.join(sorted(denominators))}) "
            f"over {len(rows)} arms that re-judge the same records; pooling them would report "
            f"{pooled}/{total} = {pooled / total * 100:.1f}%, which is a rate of neither population"
        )
    return problems
```

注意它**不判断数对不对，只判断表是否自洽**。一个检查器不该假装知道 172 这个数是不是真的；它能确定的是「172/400 与 43% 是否一致」「四个分项加起来是否等于总数」「这一行的分母有没有写」。**自洽是机械的，真实不是**——把这两件事分开，检查器才能长期有用。

## 四张模板各自的规矩

**评测表**：一个 arm 一行，`arm` 一栏写「与别的行相比唯一不同的那件事」。如果一行改了两件事，它不是一行，是两行。

**归因表**：一条样本一行，永不按类聚合成一行。聚合的归因表没法审——你无法追问「这一条为什么算数据问题」，因为那一行已经不在了。本书 30 条样本的分布是 `data 7 / ontology 17 / implementation 6 / model 0`，而 `model` 为 0 这一格只有在逐条表里才立得住（第 17 章说明了原因：这一轮没有模型阶段）。

**口径表**：每个指标三件套——定义、分母、标签（实测/推算/声明）。缺标签的账本没法审，缺分母的指标是传闻。

**降级矩阵**：策略 × 违规级别，两个分母并排。它回答的唯一问题是「发现违规之后发生什么」，而这个问题必须用两批数据分别答。

## 自己跑一遍

```bash
python3 -m cbg.evallint --out runs/C-eval-templates   # writes templates/ and lints this repo's own tables
```

产物：`templates/` 下四份模板、`runs/C-eval-templates/{metrics.json,report.md}`。linter 读的是本仓库已提交的产物（`runs/12-degradation`、`runs/15-ledger`、`bad_samples/samples.jsonl`），所以**它检查的是这本书自己**，不是假数据。

## 练习

**一、判断。** 有人给你一张表：三行，分别是「基线」「加约束」「加约束+复核」，每行的「准确率」是 0.61 / 0.68 / 0.71，没有分母。用本附录的四条检查，你会先问哪三个问题？如果他说「三批数据分别是 100、240、240 条」，这张表现在能通过 linter 吗，还差什么？

**二、动手。** 给 `lint_eval` 加第五条检查：**同一 `arm` 名出现两次必须报错**（复制粘贴行是这类表最常见的污染）。然后用本仓库的 32 行跑一遍，确认它不误报；再手工复制一行，确认它报错。最后回答：为什么这条检查比「检查数是否合理」更容易写对？
