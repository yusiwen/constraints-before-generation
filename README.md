# 约束先于生成 · Constraints Before Generation

*大模型应用中的本体、校验与退出条件*
*Ontologies, Verification, and Exit Criteria for LLM Systems*

一本双语书，一个仓库。中文版是源，英文版是改写而不是译文；两棵树共用同一份图、同一个门禁、同一套术语。

- 中文版：https://yusiwen.cn/constraints-before-generation/zh/
- English edition: https://yusiwen.cn/constraints-before-generation/en/

站点的根是语言选择页，两版分别在 `/zh/` 与 `/en/`。构建由 `.github/workflows/pages.yml` 在每次 push 时执行：它跑的就是 `scripts/verify.sh`，所以线上那棵树与通过门禁的那棵树是同一棵。

## 这本书主张什么

> 本体在 LLM 应用里是**契约层**，不是知识源。它把不可复现的模型输出，变成可交付、可审计、可回滚的工程件。
> 推论：本体的价值只能在任务评估里被证明；没有评估的本体是负债。

20 章 5 部：判据 → 作用机制 → 工程 → 评估与运营 → 边界。**不写**哲学史、OWL 语法全集、工具横评、prompt 技巧集。

书里的每一个数字都能用仓库里的命令复算。这不是谦辞：`scripts/gate.py` 会拒绝任何没有 `runs/` 产物支撑的结论，`scripts/check-pasted-code.py` 会拒绝任何与模块不一致的代码块。

## 为什么是两棵源码树

mdBook 没有内建的多语言内容支持（`book.language` 只管界面文案和 `<html lang>`；`multilingual` 字段从未实现，0.5.3 起直接报错）。可选的只有「同文件混排」和「两份构建」。选后者，因为：

- 读者要的是一份干净的英文页面和一份英文搜索索引，不是逐段对照；
- 两棵树各自独立成文，英文版可以有自己的句法与例子；
- 结构对齐可以机器检查，见 `scripts/gate.py`。

代价是正文改动要写两遍——这是明码标价的选择，不是疏忽。

## 快速开始

```bash
nix develop                       # mdBook 0.5.4 + python3
bash scripts/verify.sh            # 门禁自检 + 门禁 + 两版构建 + 构建断言（14 步）
bash scripts/serve.sh             # http://localhost:8080/zh/ 与 /en/，顶栏可切语言
```

没有 nix 时，`scripts/md.sh` 会退回 PATH 上的 `mdbook`。书里的代码只用标准库，Python ≥ 3.11 即可复算，不需要装任何东西。

## 目录

```
src/zh/  src/en/            两棵镜像源码树，目录名（slug）必须逐字相同
  SUMMARY.md                各自的结构；门禁比对两者的链接序列
  NN-slug/index.md          一章一目录
figures/                    图的唯一真相源，构建前由 scripts/sync-assets.py 分发到两棵树
theme/lang.js|css           语言按钮；用 additional-js 注入，不覆盖 index.hbs
data/terms.tsv              术语对，门禁要求两版附录 A 都出现
data/case/                  案例数据切片（GLEIF + OFAC），带 manifest 指纹
bad_samples/                30 条坏样本，每条带诊断、证据与断言
runs/                       已提交的跑批产物：报告、指标、违规记录
cbg/                        五类约束的最小实现、消融、降级、归因、反例
scripts/gate.py             结构门禁（--selftest 证明它还能失败）
scripts/build.sh            两版构建；英文版的六个覆盖项只在这里
scripts/check-pasted-code.py 正文贴的代码 vs 模块，逐字节
scripts/check-licences.py   许可声明 vs 实际文件
```

## 门禁守什么，不守什么

守：章目录成对、编号连续、SUMMARY 序列一致、代码块逐字节相同、图引用集合相同、图表副本哈希一致、术语双向出现在附录 A、字数落在各自语言的带宽内、正文代码块与模块一致、许可声明与文件一致。

不守：语义等价。英文版是不是在论证同一件事，只能人读——见 `REVIEW.md`。

## 状态

- **书**：27 页（前言 + 20 章 + 6 附录）。**27 页全部已有正文**（`status: draft`）：前言、第 1–20 章、附录 A–F。字数带只在 `draft` 及以后生效。
- **底座**：`data/case/` 两个公开来源的真实切片（GLEIF CC0 + OFAC 公有领域，400 条法人 / 19,635 条名单 / 20,233 行别名）、`bad_samples/` 30 条逐条断言的坏样本、`cbg/` 13 个模块 1,719 行。
- **第一批数字**：`runs/0-batch0/report.md`——无本体臂 40/40 故障被静默接纳，有本体臂 0/40（24 条被拒、16 条仅标记）。
- **第 10 章**：`runs/10-workshop/`——18 条能力问题对到 schema：15 条可答、3 条无米下锅（母公司 ×2、地址历史）；18 个字段里 13 个被问到，5 个没人问，其中 4 个仍被约束读、只有 `corroborationLevel` 既没问也没用；6 个阶段 6 个产出物到位。
- **第 18 章**：`runs/18-operations/`——六条候选补丁：accept 0 / needs_review 3 / reject 3，证据门未过 5 条；坏样本分三桶（420 个形状 / 197 条记录：标记 394、干净 26、拒绝 0）。
- **第 14 章**：`runs/14-wiring/`——三库接线：忘记租户过滤每个库漏 1 条；归一化把 183 条（93 实体）名字压成空键，空串查询返回 93 个实体（租户 B 视角 1）；改名要动 6 处而状态改动只动 1 处；只删事实源留 2 条残影且审计行 0，三库传播删 13 行留 0 条。
- **附录 E**：`runs/E-standards/` + `standards/links.json`——登记表从正文生成并双向核对（登记了但没用 0 项、用了但没登记 0 项、故意登记的 OpenAPI 被抓到 1 项），10 条标准里 2 条核过（GLEIF、OFAC），8 条标 `cited only`。
- **第 20 章**：`runs/20-exit/`——六个退出信号（静默率 1.00、违规率 0.43、待复核 430/千、漂移 0.0025/天、模型命中 0.25、成本 2.37 ms），判定 `keep`，但三个阈值的翻转点离当前值不到 5%；迁移清单：3,927 行里 199 行（5.1%）提本领域字段。
- **附录 C**：`runs/C-eval-templates/` + `templates/`——四份模板（评测/归因/口径/降级矩阵）+ linter：真表 32+30 行通过，三张故意弄坏的表分别被 sum / rate / evidence 抓住；跨分母合并会算出 77.3% 并给出警告。
- **附录 B**：`runs/B-expressions/` + `expressions/`——同一约束（更新日 ≤ 续期日，400 条里违反 168 次）写五种表达：Pydantic 15 行、JSON Schema 15 行（**写不出来，实测报 0**）、SHACL 19 行（委托给 SPARQL）、OWL 18 行（**写不出来**）、Cypher 3 行（查询原生）。
- **第 15 章**：`runs/15-ledger/`——十三行账本，每行带口径与标签：校验 p50 2.32 µs / p95 2.53 / p99 2.99 / max 27.94 µs，421,592 条每秒，每千条 2.37 ms（推算）；每千条待复核 430 条（人比机器贵五个数量级）；存储 2,308 B/条（记录 1,906 + 违规 84 + span 318）。
- **第 13 章**：`runs/13-drift/`——同一抽样一天后重抓：400 个 LEI 全在，1 条记录的字段变了（ISSUED→LAPSED），C5 从 172 变 173；外推一个季度约 20%。v1→v2 迁移里增量与全量 **0 条不一致**，双版本存储 2.00×。
- **第 9 章**：`runs/9-graph-query/`——四个问题 × 三种问法：三跳上图遍历 161 次操作 / 0.51 ms，建索引 148 次 / 0.44 ms（图并不更快）；聚合上图 40,985 次 / 1.91 ms 对关系库 400 次 / 0.15 ms。多跳查询初版答案 8,464，排除 92 行空别名后是 0。
- **第 7 章**：`runs/7-builder-gate/`——12 条候选规则（手写夹具，非模型输出）过六个检测器：准入 3、需复核 4、机械退回 5，人工阅读量从 12 降到 7；模型最自信的那条（续期日规则）恰是被退回的那条（与 C5 命中集 0.98 重合）。
- **第 6 章**：`runs/6-insertion/`——同一批数据过三个插入点：prompt 0/40（不可测，声明）、受约束解码 24/40 且真实数据 0 标记、后置校验 40/40。接上会丢记录的格式后，标记从 172 掉到 166 而没有任何检查失败，只有计数器发现少了 9 条。
- **第 5 章**：`runs/5-cost/`——五条约束 46 行占仓库 1.8%，评估代码占 60.7%；跑 400 条 0.926 ms（2.31 µs/条，按线性外推 10 万条 231 ms）；本体 6,176 B 对数据 5,918,997 B（1:958）；只用数据库约束或 JSON Schema 只抓 16/40 故障，抽 5% 人工复核只看到 172 条违规里的 10 条（5.8%）。
- **第 11 章**：`runs/11-extraction/`——同一批数据两种格式对照，裸逗号 CSV 丢 9 条记录 / 45 个字段（2.25%），span 回读 2400/2400 成立；这 9 条的安全性只有 C3 一条约束宽。
- **第 2–3 章**：`runs/2-minimal/`——留一法证明五条约束互不重叠（拿掉任何一条恰好静默 8 条），阶梯成本表里 R1 0.913 ms 反而比 R2 0.209 ms 贵四倍，因为 C1 的 ISO 17442 校验和占了 0.685 ms。
- **第 8 章**：`runs/8-entity-resolution/`——239 个机制真例 / 300 负例，`jaccard_0.5_v3` 精确率 1.000、召回 0.305，跨文字别名召回 0.000。
- **标注轮次**：60 对候选对、手册、逐人 token 的服务端与 kappa 脚本都已备好，**未执行**。原因写在 `annotation/README.md`：两侧没有共同标识符，判它需要领域知识，而这批样本里约四分之一是俄文——一轮由没有该背景的人做出的标注，产出的数字说明不了任何事。第 8 章因此改用机制真值。工具留在仓库里，等有资格的标注人。

## 复算

```bash
python3 scripts/case-stats.py            # 案例数据的每一个数字
python3 scripts/build-bad-samples.py     # 重建并断言 30 条坏样本
python3 -m cbg.run                       # 跑一遍并写 runs/0-batch0/
python3 -m cbg.entity_eval               # 第 8 章的三臂对照
python3 -m cbg.degradation               # 第 12 章的 16 格策略矩阵
python3 -m cbg.attribution               # 第 17 章的归因
python3 -m cbg.antipatterns              # 第 19 章的五个反例
```

## 许可

代码与正文分开授权，按路径划，不按约定：

| 内容 | 路径 | 许可 |
|---|---|---|
| 代码 | `cbg/`、`scripts/` | Apache-2.0（`LICENSE`） |
| 正文、图、主题 | `src/`、`figures/`、`theme/` | CC BY-NC-SA 4.0（`LICENSE-BOOK.md`） |
| 案例数据 | `data/case/` | 不在此二者之内——GLEIF 为 CC0 1.0，OFAC 为美国政府作品 |

这个不对称是有意的：正文可以读、可以引、可以翻译、可以拿去讲课，但不能拿去卖；里面的代码可以直接进商业系统。

安装是可选的。`pyproject.toml` 只是为了 `pip install -e .` 能给一个 `cbg-run` 命令；六条复算命令都不需要安装。
