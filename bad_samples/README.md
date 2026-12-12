# 坏样本集

30 条，全部由 `scripts/build-bad-samples.py` 从 `data/case/` 生成并逐条断言。断言失败时该脚本直接报错，不会写出过期样本。

| 类 | 条数 | 含义 |
|---|---|---|
| `baseline_bug` | 6 | 我们自己这一层在批次 0 里真实犯过的错 |
| `constraint_coverage` | 3 | 约束覆盖范围本身的局限 |
| `cross_source_match` | 8 | 跨源同名的真实后果 |
| `level_confusion` | 6 | 层级、别名、语言混用导致的关系错误 |
| `real_data_defect` | 7 | 公共数据里本来就有的缺陷，不是我们造出来的 |

## 明细

### A-RU · RU 的注册过期率：75/100

- 类：`real_data_defect`　用到它的章节：1, 17
- 证据：data/case/lei.jsonl，legalAddress.country == RU 且 registrationStatus == LAPSED
- 诊断：75/100。同一份公共登记数据里，这个比例与 DE 的 20/100 差 3.75 倍；把它当噪声处理会丢信号，当错误处理会把整片辖区误伤成「不可用」。
- 复核：`python3 scripts/case-stats.py`

### A-CN · CN 的注册过期率：33/100

- 类：`real_data_defect`　用到它的章节：1, 17
- 证据：data/case/lei.jsonl，legalAddress.country == CN 且 registrationStatus == LAPSED
- 诊断：33/100。中文法定名与英文法定名分别登记，过期判断必须落在实体上而不是某一条名字上，否则同一家公司在两种写法下会得到两个结论。
- 复核：`python3 scripts/case-stats.py`

### A-DE · DE 的注册过期率：20/100

- 类：`real_data_defect`　用到它的章节：1, 17
- 证据：data/case/lei.jsonl，legalAddress.country == DE 且 registrationStatus == LAPSED
- 诊断：20/100。四个辖区里最低的一档，常被拿来当「数据质量好」的例子；但同一批数据里 45.5% 的记录 conformity 标志为 NON_CONFORMING，两个指标说的不是一件事。
- 复核：`python3 scripts/case-stats.py`

### A-CONFORMITY · 源自带的 conformity 标志 = lapsed 的超集：182 条 NON_CONFORMING，其中 172 条 lapsed、10 条不是

- 类：`real_data_defect`　用到它的章节：12, 16
- 证据：data/case/lei.jsonl，conformityFlag 与 registrationStatus 交叉表；lapsed 但 conformity 为 CONFORMING 的有 0 条
- 诊断：我们写的 C5（ACTIVE + LAPSED）在这批数据上完全被源自带标志覆盖，一条新信息都没有。约束的价值不在于它抓到了多少，而在于它抓到了数据源没有标注的东西。
- 复核：`python3 -m cbg.run && cat runs/0-batch0/report.md`

### A-RENEWAL · nextRenewalDate 早于 lastUpdateDate 的 168 条：这不是错误

- 类：`real_data_defect`　用到它的章节：1, 12
- 证据：data/case/lei.jsonl，nextRenewalDate < lastUpdateDate
- 诊断：最容易写错的一条时序约束。续期截止日早于最后更新日，含义是「过期未续」，是事实而不是缺陷；写成 error 会把 42% 的合法记录判死。
- 复核：`python3 scripts/case-stats.py`

### A-ENTITY-SUPPLIED · 22 条 ENTITY_SUPPLIED_ONLY：没有任何第三方核验过的记录

- 类：`real_data_defect`　用到它的章节：1, 17
- 证据：data/case/lei.jsonl，registration.corroborationLevel == ENTITY_SUPPLIED_ONLY
- 诊断：同一张表里，259 条 FULLY_CORROBORATED 与 22 条自证记录看起来一模一样。不把核验级别带进结论，下游就无法区分这两类。
- 复核：`python3 scripts/case-stats.py`

### A-NONASCII · 202/400 条法定名称含非 ASCII 字符

- 类：`real_data_defect`　用到它的章节：8, 14
- 证据：data/case/lei.jsonl
- 诊断：中文、西里尔、变音符号三种情况混在一起。任何默认拉丁字母的比较都会在中文实体上静默返回「无结果」，而「无结果」和「没有风险」在下游长得一样。
- 复核：`python3 scripts/case-stats.py`

### A-EMPTY-NORM · 归一化把 91 条名字压成空串，其中 81 条靠别名才救得回来

- 类：`baseline_bug`　用到它的章节：8
- 证据：cbg/lei.py normalize_name；data/case/lei.jsonl 全西里尔名称
- 诊断：教科书式的假阴性来源：把非拉丁字符整段丢掉，表面上「没有匹配」，实质是函数返回了空字符串。这批数据里 OFAC 侧恰好没有空串，否则会全员命中。
- 复核：`python3 scripts/case-stats.py`

### A-ALIAS-TYPES · 118 条记录带别名，共 240 行，类型至少四种

- 类：`level_confusion`　用到它的章节：2, 8
- 证据：data/case/lei.jsonl，otherNames[].type
- 诊断：PREVIOUS_LEGAL_NAME、ALTERNATIVE_LANGUAGE_LEGAL_NAME 等不是同一种关系：前者是时间上的同一个实体，后者是同一个实体在另一种语言里的写法。把两者都建成「同一实体的名字」，会让「改名前后是不是同一家」这个问题变得无法回答。
- 复核：`python3 scripts/case-stats.py`

### B-SEVERSTAL · Публичное акционерное общество "Северсталь" ↔ PUBLIC JOINT STOCK COMPANY SEVERSTAL

- 类：`cross_source_match`　用到它的章节：1, 8
- 证据：data/case/lei.jsonl + sdn.jsonl，lei=213800OKDPTV6K4ONO53，program=UKRAINE-EO13662] [RUSSIA-EO14024，via alias
- 诊断：靠别名才连上的同名：只匹配法定名称会漏掉它。
- 复核：`python3 scripts/case-stats.py`

### B-SISTEMA · Публичное акционерное общество "Акционерная фина ↔ SISTEMA PUBLIC JOINT STOCK FINANCIAL CORPORATION

- 类：`cross_source_match`　用到它的章节：1, 8
- 证据：data/case/lei.jsonl + sdn.jsonl，lei=213800JSZ2UUK4QQK694，program=UKRAINE-EO13662] [RUSSIA-EO14024，via alias
- 诊断：靠别名才连上的同名：只匹配法定名称会漏掉它。
- 复核：`python3 scripts/case-stats.py`

### B-BYSTRO · Публичное акционерное общество "БыстроБанк" ↔ PUBLIC JOINT STOCK COMPANY BYSTROBANK

- 类：`cross_source_match`　用到它的章节：1, 8
- 证据：data/case/lei.jsonl + sdn.jsonl，lei=25340000QGMWTRG3X533，program=RUSSIA-EO14024，via alias
- 诊断：靠别名才连上的同名：只匹配法定名称会漏掉它。
- 复核：`python3 scripts/case-stats.py`

### B-SDM · "СДМ-Банк" (публичное акционерное общество) ↔ SDM-BANK PUBLIC JOINT STOCK COMPANY

- 类：`cross_source_match`　用到它的章节：1, 8
- 证据：data/case/lei.jsonl + sdn.jsonl，lei=25340008GF2H0T8HKN44，program=UKRAINE-EO13662] [RUSSIA-EO14024，via alias
- 诊断：靠别名才连上的同名：只匹配法定名称会漏掉它。
- 复核：`python3 scripts/case-stats.py`

### B-AIRBRIDGE · AIRBRIDGECARGO AIRLINES LIMITED LIABILITY COMPAN ↔ AIRBRIDGECARGO AIRLINES LIMITED LIABILITY COMPAN

- 类：`cross_source_match`　用到它的章节：1, 8
- 证据：data/case/lei.jsonl + sdn.jsonl，lei=2138003O29PDWBQNLH89，program=RUSSIA-EO14024，via legal name
- 诊断：唯一一条靠法定名称逐字命中的：名字越规范，越不需要别名兜底。
- 复核：`python3 scripts/case-stats.py`

### B-ADORABELLA · МЕЖДУНАРОДНАЯ КОМПАНИЯ С ОГРАНИЧЕННОЙ ОТВЕТСТВЕН ↔ ADORABELLA AG

- 类：`cross_source_match`　用到它的章节：1, 8
- 证据：data/case/lei.jsonl + sdn.jsonl，lei=2138006K8AF4JD339S40，program=RUSSIA-EO14024，via alias
- 诊断：靠别名才连上的同名：只匹配法定名称会漏掉它。
- 复核：`python3 scripts/case-stats.py`

### B-CHLODWIG · МЕЖДУНАРОДНАЯ КОМПАНИЯ С ОГРАНИЧЕННОЙ ОТВЕТСТВЕН ↔ CHLODWIG ENTERPRISES AG

- 类：`cross_source_match`　用到它的章节：1, 8
- 证据：data/case/lei.jsonl + sdn.jsonl，lei=213800HY3Z8VE6A5MX68，program=RUSSIA-EO14024，via alias
- 诊断：靠别名才连上的同名：只匹配法定名称会漏掉它。
- 复核：`python3 scripts/case-stats.py`

### B-ALIAS-SHARE · 12 条跨源命中里，11 条靠别名

- 类：`cross_source_match`　用到它的章节：1, 8, 16
- 证据：cbg/extract.py candidate_matches，同时匹配法定名称与全部别名
- 诊断：只查法定名称的基线会漏掉其中 11/12。这是第 8 章要量化的第一个数字，也是第 16 章消融里的对照臂。
- 复核：`python3 scripts/case-stats.py`

### C-UMBRELLA · Fidelity Sterling Corporate Bond Fund ↔ Fidelity Institutional Funds - Sterling Corporate Bond Fund

- 类：`level_confusion`　用到它的章节：8, 9
- 证据：data/case/lei.jsonl，lei=0XWDNLFYQWKBG0I2K420，otherNames[0].type=PREVIOUS_LEGAL_NAME
- 诊断：这一对看起来像「母基金 vs 子基金」，登记机构给的关系其实是改名：旧法定名里嵌着伞形基金的名字。相似度看到的是层级差异，登记制度说的是同一实体的两个时间。关系类型不由字符串决定——这正是「相似度算不出层级」的反向版本：它连错的方向，不是漏连。
- 复核：`python3 -c "import json;print([json.loads(l)['legalName'] for l in open('data/case/lei.jsonl') if 'Fidelity Sterling' in l])"`

### C-PREVIOUS-NAME · TAYSIDE PENSION FUND ↔ TAYSIDE SUPERANNUATION FUND（PREVIOUS_LEGAL_NAME）

- 类：`level_confusion`　用到它的章节：2, 8, 13
- 证据：data/case/lei.jsonl，lei=0JD42IUFGKQNZ15LWQ18
- 诊断：改名不是换实体。但历史文档里写的是旧名，于是「按名字查」和「按实体查」给出不同答案。本体的时间维度（同一实体、名称有效区间）就是为这一类问题存在的。
- 复核：`python3 -c "import json;print([json.loads(l)['otherNames'] for l in open('data/case/lei.jsonl') if 'TAYSIDE PENSION' in l])"`

### C-BILINGUAL · 摩根全球新兴市场混合型证券投资基金(QDII) ↔ JPMorgan Global Emerging Markets Hybrid Fund (QDII)（跨语言法定名）

- 类：`level_confusion`　用到它的章节：8, 14
- 证据：data/case/lei.jsonl，lei=21380022TACOY72IBX08
- 诊断：中文法定名与英文法定名是同一实体的两种登记，不是两个实体。中文版和英文版的书里同一个例子会以两种语言出现，读者要能认出这是同一条记录。
- 复核：`python3 -c "import json;print([json.loads(l)['otherNames'] for l in open('data/case/lei.jsonl') if '摩根全球' in l])"`

### C-MULTI-SCRIPT · 3 个别名，三种文字：Общество с ограниченной отве…

- 类：`level_confusion`　用到它的章节：8
- 证据：data/case/lei.jsonl，lei=097900BEMJ0000006171，otherNames=['Limited liability company MATADOR ', 'MATADOR Automotive Rus LLC', 'ООО "МАТАДОР Аутомотив Рус"']
- 诊断：同一实体的别名跨越拉丁、西里尔与缩写三种形态。别名不是一串同义词，而是一组带类型与语言标注的断言。
- 复核：`python3 -c "import json;[print(json.loads(l)['otherNames']) for l in open('data/case/lei.jsonl') if 'MATADOR' in l]"`

### C-LEGAL-FORM-VARIANTS · 同一实体两种法律形式写法：['BCS Holding, Limited Liabi', 'BCS Holding, LLC']

- 类：`level_confusion`　用到它的章节：3, 8
- 证据：data/case/lei.jsonl，lei=21380052EDE2C3IEYR60
- 诊断：「Limited Liability Company」与「LLC」指的是同一法律形式的两种写法。归一化要吃掉这个差别，但法律形式本身仍是一条必须保留的属性——否则「这家是不是有限责任」就答不了。
- 复核：`python3 -c "import json;[print(json.loads(l)['otherNames']) for l in open('data/case/lei.jsonl') if 'BCS Holding' in l]"`

### C-CARDINALITY · 一个归一化名在 SDN 侧对应 4 条不同条目（AL-AQSA 系列）

- 类：`baseline_bug`　用到它的章节：2, 12
- 证据：data/case/sdn.jsonl，entNum 7114/7200/7637/7638
- 诊断：matchedToListing 的基数是 0..*，不是 0..1。写成 1..1 会让入库时报唯一约束冲突，然后开发最容易做的事就是加个 LIMIT 1——把三条真实命中静默丢掉。
- 复核：`python3 -c "import json;[print(json.loads(l)['entNum'],json.loads(l)['name']) for l in open('data/case/sdn.jsonl') if 'AL-AQSA' in l]"`

### D-LEI-CHECKSUM · LEI 校验用了 IBAN 式旋转，400/400 全拒

- 类：`baseline_bug`　用到它的章节：1, 6, 12
- 证据：cbg/lei.py 注释里保留了这次错误与它的两个候选写法
- 诊断：写错的校验层比没有校验层更危险：它拒绝一切，而「全部被拒」与「数据全坏」在监控上不可区分。本轮真实发生过，耗时一轮才定位——这就是第 6 章要讲的「插入点必须能被验证」。
- 复核：`python3 -c "import sys;sys.path.insert(0,'.');from cbg.lei import lei_checksum_ok;print(lei_checksum_ok('213800OKDPTV6K4ONO53'))"`

### D-EMPTY-MATCH · 空串匹配：如果 OFAC 侧存在归一化后为空的名字，91 条记录会同时命中它

- 类：`baseline_bug`　用到它的章节：8, 12
- 证据：cbg/lei.py normalize_name + cbg/extract.py candidate_matches，无空串保护
- 诊断：本轮之所以没出事，是因为 SDN 侧恰好没有空串（实测 0 条）。这是运气，不是设计。约束层能抓住这一类问题的方式是给匹配加前置条件，而不是等它发生。
- 复核：`python3 -c "import sys;sys.path.insert(0,'.');from cbg import extract;from cbg.lei import normalize_name;print(sum(1 for r in extract.load_listings() if not normalize_name(r['name'])))"`

### D-FLAG-VS-REFUSE · 消融里 40 条故障：拒绝 24 条、仅标记 16 条、静默接纳 0 条

- 类：`baseline_bug`　用到它的章节：12, 16
- 证据：runs/0-batch0/report.md，per kind 表
- 诊断：「挡住」有两种，代价不同。error 级能拒绝，warn 级只能标记；只要消费方不读标记，标记就等于没发生。第 12 章要把这三种降级策略的代价分开算。
- 复核：`python3 -m cbg.run`

### D-SILENT-BASELINE · 无本体臂：40 条故障全部被静默接纳

- 类：`baseline_bug`　用到它的章节：16, 17
- 证据：runs/0-batch0/metrics.json，arms.without_ontology.silently_admitted = 40
- 诊断：这不是「没有本体就全错」，而是「没有本体时，错的东西和好的东西在存储里不可区分」。第 16 章的消融要报的是这个差值，不是笼统的准确率。
- 复核：`python3 -m cbg.run`

### E-NO-FIRE · C1/C2/C3 在 400 条真实数据上 0 次触发

- 类：`constraint_coverage`　用到它的章节：12, 16
- 证据：cbg/schema.py 的五条约束 vs runs/0-batch0/metrics.json 的 by_constraint
- 诊断：数据源在设计上已经排除了这三类错误（校验和在签发时保证、法定名称必填、状态是枚举）。所以约束的价值不能按「抓到多少」衡量，而要按「谁能破坏它」衡量——这一条决定了第 4 章判据的写法。
- 复核：`python3 -m cbg.run`

### E-FAULTS-ALL-SEEN · 5 类 × 8 条故障，全部被至少一条约束注意到（漏网 0）

- 类：`constraint_coverage`　用到它的章节：16, 17
- 证据：runs/0-batch0/metrics.json，faults_no_constraint_noticed = 0
- 诊断：五条约束覆盖五类故障，是设计使然，不是结果。真正的问题是：如果下一类错误不在这五类里呢？第 19 章的反例集里有一条就是「约束全集被当成完备」。
- 复核：`python3 -m cbg.run`

### E-REAL-VS-INJECTED · 真实数据 0 条被拒，注入故障 24 条被拒

- 类：`constraint_coverage`　用到它的章节：16
- 证据：runs/0-batch0/metrics.json 与 report.md
- 诊断：两个数字必须分开报。只报「拒绝率 0%」会让人以为约束层没用；只报「40 条故障全挡住」会让人以为生产数据正在被大规模拦截。
- 复核：`python3 -m cbg.run`
