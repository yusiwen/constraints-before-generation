# cbg-book

**《约束先于生成：大模型应用中的本体、校验与退出条件》**
*Constraints Before Generation: Ontologies, Verification, and Exit Criteria for LLM Systems*

一本双语书，一个仓库。中文版是源，英文版是改写而不是译文；两棵树共用同一份图、同一个门禁、同一套术语。

## 这本书主张什么

> 本体在 LLM 应用里是**契约层**，不是知识源。它把不可复现的模型输出，变成可交付、可审计、可回滚的工程件。
> 推论：本体的价值只能在任务评估里被证明；没有评估的本体是负债。

20 章 5 部：判据 → 作用机制 → 工程 → 评估与运营 → 边界。**不写**哲学史、OWL 语法全集、工具横评、prompt 技巧集。

## 为什么是两棵源码树

mdBook 没有内建的多语言内容支持（`book.language` 只管界面文案和 `<html lang>`；`multilingual` 字段从未实现，0.5.3 起直接报错）。可选的只有「同文件混排」和「两份构建」。选后者，因为：

- 读者要的是一份干净的英文页面和一份英文搜索索引，不是逐段对照；
- 两棵树各自独立成文，英文版可以有自己的句法与例子；
- 结构对齐可以机器检查，见 `scripts/gate.py`。

代价是正文改动要写两遍——这是明码标价的选择，不是疏忽。

## 快速开始

```bash
nix develop                       # mdBook 0.5.4 + python3
bash scripts/verify.sh            # 门禁自检 + 门禁 + 两版构建 + 构建断言
bash scripts/serve.sh             # http://localhost:8080/zh/ 与 /en/，顶栏可切语言
```

没有 nix 时，`scripts/md.sh` 会退回 PATH 上的 `mdbook`。

## 目录

```
src/zh/  src/en/            两棵镜像源码树，目录名（slug）必须逐字相同
  SUMMARY.md                各自的结构；门禁比对两者的链接序列
  NN-slug/index.md          一章一目录
figures/                    图的唯一真相源，构建前由 scripts/sync-assets.py 分发到两棵树
theme/lang.js|css           语言按钮；用 additional-js 注入，不覆盖 index.hbs
data/terms.tsv              术语对，门禁要求两版附录 A 都出现
scripts/gate.py             结构门禁（--selftest 证明它还能失败）
scripts/build.sh            两版构建；英文版的六个覆盖项只在这里
```

## 门禁守什么，不守什么

守：章目录成对、编号连续、SUMMARY 序列一致、代码块逐字节相同、图引用集合相同、图表副本哈希一致、术语双向出现在附录 A、字数落在各自语言的带宽内。

不守：语义等价。英文版是不是在论证同一件事，只能人读——见 `REVIEW.md`。

## 状态

- **书**：26 页（前言 + 20 章 + 5 附录）全部为**提纲**，每页带 `<!-- status: outline -->` 与本章论点。字数带只在 `draft` 及以后生效。
- **底座（批次 0 已完成）**：`data/case/` 两个公开来源的真实切片（GLEIF CC0 + OFAC 公有领域，400 条法人 / 19,635 条名单）、`bad_samples/` 30 条逐条断言的坏样本、`cbg/` 五类约束的最小实现与消融开关。正文里贴出的 6 个关键函数由 `scripts/check-pasted-code.py` 对着模块逐字节校验（12 块，两语种），漂移即红。
- **第一批数字**：见 `runs/0-batch0/report.md`——无本体臂 40/40 故障被静默接纳，有本体臂 0/40，其中 24 条被拒、16 条仅标记。
- **标注轮次（rater A 已判完）**：`annotation/` 有 60 对跨源候选对、标注手册、逐人 token 的服务端与 kappa 脚本。rater A 判完 60 条（SAME 12 / DIFFERENT 47 / UNKNOWN 1），三道闸门已在真浏览器里验过。等第二个标注人。

## 复算

```bash
python3 scripts/case-stats.py            # 案例数据的每一个数字
python3 scripts/build-bad-samples.py     # 重建并断言 30 条坏样本
python3 -m cbg.run                       # 跑一遍并写 runs/0-batch0/

python3 scripts/annotate-server.py --annotator raterB --port 8787   # 标注轮次
python3 scripts/kappa.py annotation/labels-raterA.jsonl annotation/labels-raterB.jsonl
```

## 许可

代码与正文分开授权，按路径划，不按约定：

| 内容 | 路径 | 许可 |
|---|---|---|
| 代码 | `cbg/`、`scripts/` | Apache-2.0（`LICENSE`） |
| 正文、图、主题 | `src/`、`figures/`、`theme/` | CC BY-NC-SA 4.0（`LICENSE-BOOK`） |
| 案例数据 | `data/case/` | 不在此二者之内——GLEIF 为 CC0 1.0，OFAC 为美国政府作品 |

这个不对称是有意的：正文可以读、可以引、可以翻译、可以拿去讲课，但不能拿去卖；里面的代码可以直接进商业系统。

安装是可选的。`pyproject.toml` 只是为了 `pip install -e .` 能给一个 `cbg-run` 命令；六条复算命令都不需要安装。
