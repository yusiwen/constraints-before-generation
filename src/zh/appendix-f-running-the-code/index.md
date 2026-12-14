<!-- status: draft -->

# 附录 F　怎么跑这本书的代码

> **论点**：书里的每个数字都能用一条命令复算，读者不该为了跑一个函数去装十个包。
>
> **本附录交付**：一套环境说明、一张命令对照表、一份「跑对了没有」的数字清单

## 你不需要装任何东西

全部代码只依赖 Python 标准库，Python 3.11 以上即可（本机实测 3.14.9）。没有 numpy、没有 pandas、没有 ORM、没有模型客户端。这不是洁癖，是为了让「复算」这件事的门槛低到任何人十分钟内能做完。

唯一的外部依赖是数据，而数据已经在仓库里。

## 目录地图

| 路径 | 里面是什么 |
|---|---|
| `cbg/` | 可运行的包：约束、策略、消融、匹配评测、降级矩阵、归因、反例复现 |
| `scripts/` | 数据抓取、坏样本构建、标注服务、门禁与校验脚本 |
| `data/case/` | 案例切片：`lei.jsonl`（400 条）、`sdn.jsonl`（19,635 条）、`manifest.json` |
| `bad_samples/` | 30 条坏样本，每条带诊断、证据与断言 |
| `runs/` | 每章的实测产物：`metrics.json` 与 `report.md` |
| `src/zh/`、`src/en/` | 书稿正文，一章一个目录 |
| `annotation/` | 人工标注轮的候选对与手册（备好未执行） |

## 二十一条命令，对应十九章与附录 B、C、E

| 章 | 命令 | 产物 |
|---|---|---|
| 1 | `python3 -m cbg.run --out runs/0-batch0` | 准入/标记/拒绝分布与消融表 |
| 2、3 | `python3 -m cbg.minimal --out runs/2-minimal` | 留一法、5×5 矩阵、阶梯成本 |
| 5 | `python3 -m cbg.cost --out runs/5-cost` | 成本表、三种替代的上限、变更引用面 |
| 6 | `python3 -m cbg.insertion --out runs/6-insertion` | 三个插入点各自抓到多少、漏掉几类 |
| 7 | `python3 -m cbg.builder_gate --out runs/7-builder-gate` | 12 条候选规则的机械判定与退回理由 |
| 9 | `python3 -m cbg.graph_query --out runs/9-graph-query` | 四个问题 × 三种问法的答案与成本 |
| 13 | `python3 -m cbg.drift --out runs/13-drift` | 两批数据的漂移、v1→v2 迁移的全量与增量对比 |
| 15 | `python3 -m cbg.ledger --out runs/15-ledger` | 十三行账本：延迟、吞吐、待复核、存储 |
| B | `python3 -m cbg.expressions --out runs/B-expressions` | 五份表达 + 差异表（JSON Schema 实测报 0，Python 报 168） |
| C | `python3 -m cbg.evallint --out runs/C-eval-templates` | 四份模板 + 对本仓库 32+30 行的机械检查 |
| 20 | `python3 -m cbg.exit_criteria --out runs/20-exit` | 六个退出信号、判定、四个阈值翻转点 |
| E | `python3 -m cbg.standards --out runs/E-standards` | 从正文生成的标准登记表，双向核对 + 链接快照 |
| 14 | `python3 -m cbg.wiring --out runs/14-wiring` | 三库接线：租户过滤、空键归一化、两个增量、三种删除残影 |
| 18 | `python3 -m cbg.operations --out runs/18-operations` | 六条补丁的三列数字、证据门、四种真实异常的桶分布 |
| 10 | `python3 -m cbg.workshop --out runs/10-workshop` | 十八条 CQ 对到 schema：可答 / 无米下锅 / 没人问的字段 |
| 11 | `python3 -m cbg.extraction --out runs/11-extraction` | 两种格式的结构性损失、span 校验率 |
| 8 | `python3 -m cbg.entity_eval --out runs/8-entity-resolution` | 239 正例 / 300 负例的四条判据 |
| 12 | `python3 -m cbg.degradation --out runs/12-degradation` | 四种降级策略的代价矩阵 |
| 16 | `python3 -m cbg.run --out runs/0-batch0-wo --without-ontology` | 摘掉约束的那条臂 |
| 17 | `python3 -m cbg.attribution --out runs/17-attribution` | 30 条坏样本的归因分布 |
| 19 | `python3 -m cbg.antipatterns --out runs/19-antipatterns` | 五个反例的复现数字 |

一条命令跑完全部（含双语门禁与两版构建）：

```bash
bash scripts/verify.sh
```

## 数据从哪来

`data/case/` 里的两个文件已经随仓库提交，克隆下来就能跑。它们来自两个公开源：GLEIF 的法人登记（CC0 1.0）与美国财政部的制裁名单（美国政府作品）。抽样与字段处理写在 `data/case/README.md` 与附录 D 里。

要自己重抓一遍（会覆盖 `data/case/`，需要网络）：

```bash
python3 scripts/fetch-case.py
```

它做两件事：按 CN/DE/GB/RU 各取 100 条 LEI 记录；下载 SDN、ALT、ADD 三张表并按 `ent_num` 合并地址。重抓之后数字可能变（源在更新），所以书里所有数字都注明了来自哪一次运行。

## 怎么确认你跑对了

不要求逐字节一致（时间戳与毫秒数会变），但这几个数字必须对上，它们分别来自不同章节：

| 数字 | 来自 | 含义 |
|---|---|---|
| 40 → 0 | `runs/0-batch0/metrics.json` | 注入故障被静默接纳的条数，两条臂 |
| 228 / 172 / 0 | 同上 | 真实数据的准入 / 标记 / 拒绝 |
| 0.305 | `runs/8-entity-resolution/metrics.json` | 别名解析最好一档的召回 |
| 227 / 0 | `runs/19-antipatterns/metrics.json` | 没预料到的故障条数 / 被约束抓到的条数 |

对不上，通常不是代码坏了，而是数据换了或工作目录不对——所有命令都假定你在仓库根目录执行。

## 一个环境坑（作者机器上出现过）

如果你的 `PYTHONPATH` 指向了另一个 Python 版本的 `site-packages`，`python3 -m cbg.run` 可能报 `ModuleNotFoundError` 或导入到错误的编译产物。绕法是临时清掉这个变量：

```bash
env -u PYTHONPATH python3 -m cbg.run --out runs/0-batch0
```

正文里的命令一律写成不带前缀的普通形式。写完这一页我把命令里的前缀全部删掉重跑了一遍，全部通过——纯标准库的模块不受 `PYTHONPATH` 影响，那个前缀只在导入第三方包（比如图像库、模型客户端）时才真正需要。它是本机环境的历史遗留，不该出现在教材里。

## 练习题要怎么跑

每章的动手练习会指向具体文件：第 1 章改 `cbg/lei.py` 的归一化，第 2 章给 `cbg/schema.py` 加第六条约束，第 16 章给 `cbg/experiments.py` 加第六类故障，第 17 章改 `cbg/attribution.py` 的归因映射，第 19 章给 `cbg/antipatterns.py` 加第六个复现。

改完跑 `bash scripts/verify.sh`。它会把断言、字数带宽、代码块一致性与两版构建全部过一遍——写坏了哪一条，它直接告诉你是哪一类：`structure` / `code` / `length` / `terms`。

## 也可以装成包，但不是必须

`pyproject.toml` 里没有任何运行时依赖，`pip install -e .` 只会多给你一个 `cbg-run` 命令与一条 `runs/0-batch0` 的入口。二十一条复算命令用 `python3 -m cbg.xxx` 就够了；如果你的机器上装不了包（离线、受限），这本书一行都不缺。

## 正文里贴的代码是被校验过的

十五章正文里各贴了一个关键函数的全文（第 1 章的 `normalize_name`、第 2 章的 `c2_cardinality_legal_name`、第 3 章的 `c5_cross_field_status`、第 5 章的 `runtime`、第 6 章的 `decoding_violations`、第 7 章的 `localisation`、第 9 章的 `three_hop_collisions`、第 11 章的 `extract_labelled_spans`、第 13 章的 `apply_delta`、第 15 章的 `validation_latency`、第 8 章的 `normalize_v3`、第 12 章的 `decide`、第 16 章的 `build_faults`、第 17 章的 `load_samples`、第 19 章的 `s4_silent_infra`）。它们不是抄进去的：每个代码块上方有一个定位标记，形如

```text
<!-- code: cbg/validate.py#decide -->
```

`scripts/check-pasted-code.py` 会导入那个对象、取它的源码、与代码块逐字节比对，并检查两版书贴的是同一组函数。一共 30 块（15 个函数 × 2 语种），任何一块漂移都会让 `verify.sh` 变红。这条检查是这本书对自己的第 1 章要求的同一件事：**带出处的结论才可复核。**

## 这一页为什么值得单独存在

因为「代码在仓库里」和「读者能跑起来」是两件事。前者只要求文件存在，后者要求：知道装什么（这里是不用装）、知道数据在哪（仓库里）、知道跑哪条命令（二十一条）、知道跑对了没有（四个数字）、知道坏了怎么查（`verify.sh` 的分类报错）。

这五件事缺任何一件，读者就会在第一步停下，然后相信你的数字。这是我最不想要的结果。
