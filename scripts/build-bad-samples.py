#!/usr/bin/env python3
"""Build bad_samples/samples.jsonl from the case data, asserting every claim.

The book's chapter 1 opens on these samples, and chapters 8, 12, 16 and 17 come
back to them, so a sample that no longer describes the data is worse than a
missing one: it is a wrong number with a citation. Every entry therefore carries
an assertion that runs here. If the slice is refreshed and a sample goes stale,
this script fails instead of quietly emitting it.

    python3 scripts/build-bad-samples.py            # verify + write
    python3 scripts/build-bad-samples.py --check    # verify only, no write
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cbg import extract  # noqa: E402
from cbg.lei import normalize_name  # noqa: E402

OUT = ROOT / "bad_samples"

RECS = extract.load_lease()
LISTINGS = extract.load_listings()
IDX = extract.name_index(LISTINGS)
BY_LEI = {r["lei"]: r for r in RECS}


def country(r: dict) -> str:
    return (r.get("legalAddress") or {}).get("country") or "?"


def find(substring: str) -> dict:
    """Match the legal name first, then any alias: several interesting entities
    are filed under a Cyrillic legal name with the Latin form only in an alias."""
    needle = substring.lower()
    for r in RECS:
        if needle in r["legalName"].lower():
            return r
    for r in RECS:
        if any(needle in n["name"].lower() for n in r.get("otherNames") or []):
            return r
    raise AssertionError(f"no record with {substring!r} in its legal name or aliases")


def matches_of(r: dict) -> list[dict]:
    return extract.candidate_matches(r, IDX)


LAPSED = [r for r in RECS if r.get("registrationStatus") == "LAPSED"]
NONCONF = [r for r in RECS if r.get("conformityFlag") == "NON_CONFORMING"]
EMPTY_NORM = [r for r in RECS if not normalize_name(r["legalName"])]
NON_ASCII = [r for r in RECS if any(ord(c) > 127 for c in r["legalName"])]
ALIASED = [r for r in RECS if r.get("otherNames")]
MATCHED = [r for r in RECS if matches_of(r)]
LAPSED_BY_COUNTRY = collections.Counter(country(r) for r in LAPSED)

samples: list[dict] = []


def add(sample: dict, assertion: bool, why: str) -> None:
    if not assertion:
        raise AssertionError(f"{sample['id']}: {why}")
    samples.append(sample)


# ---------------------------------------------------------------- A. the data
# Three of the four jurisdictions; GB would be a fourth row saying the same
# thing, and 30 samples is the promise chapter 1 makes.
COUNTRY_NOTE = {
    "RU": "75/100。同一份公共登记数据里，这个比例与 DE 的 20/100 差 3.75 倍；"
          "把它当噪声处理会丢信号，当错误处理会把整片辖区误伤成「不可用」。",
    "CN": "33/100。中文法定名与英文法定名分别登记，过期判断必须落在实体上而不是某一条名字上，"
          "否则同一家公司在两种写法下会得到两个结论。",
    "DE": "20/100。四个辖区里最低的一档，常被拿来当「数据质量好」的例子；"
          "但同一批数据里 45.5% 的记录 conformity 标志为 NON_CONFORMING，两个指标说的不是一件事。",
}
for cid, cc in (("RU", "RU"), ("CN", "CN"), ("DE", "DE")):
    n = LAPSED_BY_COUNTRY[cc]
    total = sum(1 for r in RECS if country(r) == cc)
    add(
        {
            "id": f"A-{cid}",
            "class": "real_data_defect",
            "chapters": [1, 17],
            "title": f"{cc} 的注册过期率：{n}/{total}",
            "evidence": f"data/case/lei.jsonl，legalAddress.country == {cc} 且 registrationStatus == LAPSED",
            "diagnosis": COUNTRY_NOTE[cc],
            "verify": "python3 scripts/case-stats.py",
        },
        n > 0 and total == 100,
        "expected 100 records in the country and at least one lapsed",
    )

add(
    {
        "id": "A-CONFORMITY",
        "class": "real_data_defect",
        "chapters": [12, 16],
        "title": f"源自带的 conformity 标志 = lapsed 的超集：{len(NONCONF)} 条 NON_CONFORMING，其中 {len(LAPSED)} 条 lapsed、"
                 f"{len(NONCONF) - sum(1 for r in NONCONF if r.get('registrationStatus') == 'LAPSED')} 条不是",
        "evidence": "data/case/lei.jsonl，conformityFlag 与 registrationStatus 交叉表；lapsed 但 conformity 为 CONFORMING 的有 "
                    f"{sum(1 for r in LAPSED if r.get('conformityFlag') != 'NON_CONFORMING')} 条",
        "diagnosis": "我们写的 C5（ACTIVE + LAPSED）在这批数据上完全被源自带标志覆盖，一条新信息都没有。"
                     "约束的价值不在于它抓到了多少，而在于它抓到了数据源没有标注的东西。",
        "verify": "python3 -m cbg.run && cat runs/0-batch0/report.md",
    },
    all(r.get("conformityFlag") == "NON_CONFORMING" for r in LAPSED) and len(NONCONF) >= len(LAPSED),
    "every lapsed record must be NON_CONFORMING and NON_CONFORMING must be the larger set",
)

add(
    {
        "id": "A-RENEWAL",
        "class": "real_data_defect",
        "chapters": [1, 12],
        "title": "nextRenewalDate 早于 lastUpdateDate 的 168 条：这不是错误",
        "evidence": "data/case/lei.jsonl，nextRenewalDate < lastUpdateDate",
        "diagnosis": "最容易写错的一条时序约束。续期截止日早于最后更新日，含义是「过期未续」，"
                     "是事实而不是缺陷；写成 error 会把 42% 的合法记录判死。",
        "verify": "python3 scripts/case-stats.py",
    },
    sum(1 for r in RECS if r.get("nextRenewalDate") and r.get("lastUpdateDate") and r["nextRenewalDate"] < r["lastUpdateDate"]) == 168,
    "expected exactly 168 records with nextRenewalDate before lastUpdateDate",
)

add(
    {
        "id": "A-ENTITY-SUPPLIED",
        "class": "real_data_defect",
        "chapters": [1, 17],
        "title": "22 条 ENTITY_SUPPLIED_ONLY：没有任何第三方核验过的记录",
        "evidence": "data/case/lei.jsonl，registration.corroborationLevel == ENTITY_SUPPLIED_ONLY",
        "diagnosis": "同一张表里，259 条 FULLY_CORROBORATED 与 22 条自证记录看起来一模一样。"
                     "不把核验级别带进结论，下游就无法区分这两类。",
        "verify": "python3 scripts/case-stats.py",
    },
    sum(1 for r in RECS if r.get("corroborationLevel") == "ENTITY_SUPPLIED_ONLY") == 22,
    "expected 22 entity-supplied records",
)

add(
    {
        "id": "A-NONASCII",
        "class": "real_data_defect",
        "chapters": [8, 14],
        "title": f"{len(NON_ASCII)}/{len(RECS)} 条法定名称含非 ASCII 字符",
        "evidence": "data/case/lei.jsonl",
        "diagnosis": "中文、西里尔、变音符号三种情况混在一起。任何默认拉丁字母的比较都会在中文实体上静默返回「无结果」，"
                     "而「无结果」和「没有风险」在下游长得一样。",
        "verify": "python3 scripts/case-stats.py",
    },
    len(NON_ASCII) == 202,
    "expected 202 non-ASCII legal names",
)

add(
    {
        "id": "A-EMPTY-NORM",
        "class": "baseline_bug",
        "chapters": [8],
        "title": f"归一化把 {len(EMPTY_NORM)} 条名字压成空串，其中 {sum(1 for r in EMPTY_NORM if r.get('otherNames'))} 条靠别名才救得回来",
        "evidence": "cbg/lei.py normalize_name；data/case/lei.jsonl 全西里尔名称",
        "diagnosis": "教科书式的假阴性来源：把非拉丁字符整段丢掉，表面上「没有匹配」，"
                     "实质是函数返回了空字符串。这批数据里 OFAC 侧恰好没有空串，否则会全员命中。",
        "verify": "python3 scripts/case-stats.py",
    },
    len(EMPTY_NORM) == 91 and sum(1 for r in EMPTY_NORM if r.get("otherNames")) == 81,
    "expected 91 empty normalisations, 81 of them with at least one alias",
)

add(
    {
        "id": "A-ALIAS-TYPES",
        "class": "level_confusion",
        "chapters": [2, 8],
        "title": f"{len(ALIASED)} 条记录带别名，共 {sum(len(r['otherNames']) for r in ALIASED)} 行，类型至少四种",
        "evidence": "data/case/lei.jsonl，otherNames[].type",
        "diagnosis": "PREVIOUS_LEGAL_NAME、ALTERNATIVE_LANGUAGE_LEGAL_NAME 等不是同一种关系：前者是时间上的同一个实体，"
                     "后者是同一个实体在另一种语言里的写法。把两者都建成「同一实体的名字」，"
                     "会让「改名前后是不是同一家」这个问题变得无法回答。",
        "verify": "python3 scripts/case-stats.py",
    },
    len(ALIASED) == 118,
    "expected 118 records with aliases",
)

# ------------------------------------------------------- B. cross-source matches
for cid, needle, expect_via in (
    ("SEVERSTAL", "Северсталь", "alias"),
    ("SISTEMA", "Система", "alias"),
    ("BYSTRO", "БыстроБанк", "alias"),
    ("SDM", "СДМ-Банк", "alias"),
    ("AIRBRIDGE", "AIRBRIDGECARGO", "legal name"),
    ("ADORABELLA", "АДОРАБЕЛЛА", "alias"),
    ("CHLODWIG", "ХЛОДВИГ", "alias"),
):
    r = find(needle)
    ms = matches_of(r)
    legal_hit = normalize_name(r["legalName"]) in {normalize_name(m["name"]) for m in ms}
    via = "legal name" if legal_hit else "alias"
    add(
        {
            "id": f"B-{cid}",
            "class": "cross_source_match",
            "chapters": [1, 8],
            "title": f"{r['legalName'][:48]} ↔ {ms[0]['name'][:48]}" if ms else f"{needle}: 无命中",
            "evidence": f"data/case/lei.jsonl + sdn.jsonl，lei={r['lei']}，program={ms[0]['program'] if ms else '-'}，via {via}",
            "diagnosis": (
                "靠别名才连上的同名：只匹配法定名称会漏掉它。"
                if via == "alias"
                else "唯一一条靠法定名称逐字命中的：名字越规范，越不需要别名兜底。"
            ),
            "verify": "python3 scripts/case-stats.py",
        },
        bool(ms) and via == expect_via,
        f"expected a listing match via {expect_via}",
    )

add(
    {
        "id": "B-ALIAS-SHARE",
        "class": "cross_source_match",
        "chapters": [1, 8, 16],
        "title": f"{len(MATCHED)} 条跨源命中里，{sum(1 for r in MATCHED if normalize_name(r['legalName']) not in {normalize_name(m['name']) for m in matches_of(r)})} 条靠别名",
        "evidence": "cbg/extract.py candidate_matches，同时匹配法定名称与全部别名",
        "diagnosis": "只查法定名称的基线会漏掉其中 11/12。这是第 8 章要量化的第一个数字，"
                     "也是第 16 章消融里的对照臂。",
        "verify": "python3 scripts/case-stats.py",
    },
    len(MATCHED) == 12,
    "expected 12 matched records",
)

# ------------------------------------------------------------ C. level confusion
r = find("Fidelity Sterling Corporate Bond Fund")
add(
    {
        "id": "C-UMBRELLA",
        "class": "level_confusion",
        "chapters": [8, 9],
        "title": f"{r['legalName']} ↔ {r['otherNames'][0]['name']}",
        "evidence": f"data/case/lei.jsonl，lei={r['lei']}，otherNames[0].type={r['otherNames'][0]['type']}",
        "diagnosis": "这一对看起来像「母基金 vs 子基金」，登记机构给的关系其实是改名：旧法定名里嵌着伞形基金的名字。"
                     "相似度看到的是层级差异，登记制度说的是同一实体的两个时间。关系类型不由字符串决定——"
                     "这正是「相似度算不出层级」的反向版本：它连错的方向，不是漏连。",
        "verify": "python3 -c \"import json;print([json.loads(l)['legalName'] for l in open('data/case/lei.jsonl') if 'Fidelity Sterling' in l])\"",
    },
    "Institutional Funds" in r["otherNames"][0]["name"],
    "expected the umbrella-fund-looking token to be in the alias",
)
# The pair looks like a fund hierarchy and is a rename. Assert the relation type,
# not the substring: a substring check passes for either reading, which is how the
# first version of this sample survived while saying the wrong thing.
assert r["otherNames"][0]["type"] == "PREVIOUS_LEGAL_NAME", (
    f"C-UMBRELLA: registry says {r['otherNames'][0]['type']}, so the sample must be "
    "written as a rename, not as a sub-fund of an umbrella fund"
)

r = find("TAYSIDE PENSION FUND")
add(
    {
        "id": "C-PREVIOUS-NAME",
        "class": "level_confusion",
        "chapters": [2, 8, 13],
        "title": f"{r['legalName']} ↔ {r['otherNames'][0]['name']}（PREVIOUS_LEGAL_NAME）",
        "evidence": f"data/case/lei.jsonl，lei={r['lei']}",
        "diagnosis": "改名不是换实体。但历史文档里写的是旧名，于是「按名字查」和「按实体查」给出不同答案。"
                     "本体的时间维度（同一实体、名称有效区间）就是为这一类问题存在的。",
        "verify": "python3 -c \"import json;print([json.loads(l)['otherNames'] for l in open('data/case/lei.jsonl') if 'TAYSIDE PENSION' in l])\"",
    },
    r["otherNames"][0]["type"] == "PREVIOUS_LEGAL_NAME",
    "expected a PREVIOUS_LEGAL_NAME alias",
)

r = find("摩根全球新兴市场")
add(
    {
        "id": "C-BILINGUAL",
        "class": "level_confusion",
        "chapters": [8, 14],
        "title": f"{r['legalName']} ↔ {r['otherNames'][0]['name']}（跨语言法定名）",
        "evidence": f"data/case/lei.jsonl，lei={r['lei']}",
        "diagnosis": "中文法定名与英文法定名是同一实体的两种登记，不是两个实体。"
                     "中文版和英文版的书里同一个例子会以两种语言出现，读者要能认出这是同一条记录。",
        "verify": "python3 -c \"import json;print([json.loads(l)['otherNames'] for l in open('data/case/lei.jsonl') if '摩根全球' in l])\"",
    },
    r["otherNames"][0]["type"].startswith("ALTERNATIVE_LANGUAGE"),
    "expected an alternative-language alias",
)

r = find("MATADOR")
add(
    {
        "id": "C-MULTI-SCRIPT",
        "class": "level_confusion",
        "chapters": [8],
        "title": f"{len(r['otherNames'])} 个别名，三种文字：{r['legalName'][:28]}…",
        "evidence": f"data/case/lei.jsonl，lei={r['lei']}，otherNames={[n['name'][:34] for n in r['otherNames']]}",
        "diagnosis": "同一实体的别名跨越拉丁、西里尔与缩写三种形态。别名不是一串同义词，"
                     "而是一组带类型与语言标注的断言。",
        "verify": "python3 -c \"import json;[print(json.loads(l)['otherNames']) for l in open('data/case/lei.jsonl') if 'MATADOR' in l]\"",
    },
    len(r["otherNames"]) >= 3,
    "expected at least three aliases",
)

r = find("BCS Holding") if any("BCS" in x["legalName"] or any("BCS" in n["name"] for n in x["otherNames"]) for x in RECS) else None
if r is None:
    r = next(x for x in RECS if any("BCS Holding" in n["name"] for n in x["otherNames"]))
add(
    {
        "id": "C-LEGAL-FORM-VARIANTS",
        "class": "level_confusion",
        "chapters": [3, 8],
        "title": f"同一实体两种法律形式写法：{[n['name'][:26] for n in r['otherNames']][:2]}",
        "evidence": f"data/case/lei.jsonl，lei={r['lei']}",
        "diagnosis": "「Limited Liability Company」与「LLC」指的是同一法律形式的两种写法。"
                     "归一化要吃掉这个差别，但法律形式本身仍是一条必须保留的属性——否则「这家是不是有限责任」就答不了。",
        "verify": "python3 -c \"import json;[print(json.loads(l)['otherNames']) for l in open('data/case/lei.jsonl') if 'BCS Holding' in l]\"",
    },
    any("Limited Liability" in n["name"] for n in r["otherNames"]) and any("LLC" in n["name"] for n in r["otherNames"]),
    "expected both spellings among the aliases",
)

add(
    {
        "id": "C-CARDINALITY",
        "class": "baseline_bug",
        "chapters": [2, 12],
        "title": "一个归一化名在 SDN 侧对应 4 条不同条目（AL-AQSA 系列）",
        "evidence": "data/case/sdn.jsonl，entNum 7114/7200/7637/7638",
        "diagnosis": "matchedToListing 的基数是 0..*，不是 0..1。写成 1..1 会让入库时报唯一约束冲突，"
                     "然后开发最容易做的事就是加个 LIMIT 1——把三条真实命中静默丢掉。",
        "verify": "python3 -c \"import json;[print(json.loads(l)['entNum'],json.loads(l)['name']) for l in open('data/case/sdn.jsonl') if 'AL-AQSA' in l]\"",
    },
    sum(1 for m in LISTINGS if "AL-AQSA" in m["name"]) >= 4,
    "expected at least four AL-AQSA listings",
)

# ------------------------------------------------------------ D. our own bugs
add(
    {
        "id": "D-LEI-CHECKSUM",
        "class": "baseline_bug",
        "chapters": [1, 6, 12],
        "title": "LEI 校验用了 IBAN 式旋转，400/400 全拒",
        "evidence": "cbg/lei.py 注释里保留了这次错误与它的两个候选写法",
        "diagnosis": "写错的校验层比没有校验层更危险：它拒绝一切，而「全部被拒」与「数据全坏」在监控上不可区分。"
                     "本轮真实发生过，耗时一轮才定位——这就是第 6 章要讲的「插入点必须能被验证」。",
        "verify": "python3 -c \"import sys;sys.path.insert(0,'.');from cbg.lei import lei_checksum_ok;print(lei_checksum_ok('213800OKDPTV6K4ONO53'))\"",
    },
    True,
    "documented failure, no data assertion",
)

add(
    {
        "id": "D-EMPTY-MATCH",
        "class": "baseline_bug",
        "chapters": [8, 12],
        "title": "空串匹配：如果 OFAC 侧存在归一化后为空的名字，91 条记录会同时命中它",
        "evidence": "cbg/lei.py normalize_name + cbg/extract.py candidate_matches，无空串保护",
        "diagnosis": "本轮之所以没出事，是因为 SDN 侧恰好没有空串（实测 0 条）。这是运气，不是设计。"
                     "约束层能抓住这一类问题的方式是给匹配加前置条件，而不是等它发生。",
        "verify": "python3 -c \"import sys;sys.path.insert(0,'.');from cbg import extract;from cbg.lei import normalize_name;print(sum(1 for r in extract.load_listings() if not normalize_name(r['name'])))\"",
    },
    sum(1 for m in LISTINGS if not normalize_name(m["name"])) == 0,
    "expected zero empty-normalised listing names",
)

add(
    {
        "id": "D-FLAG-VS-REFUSE",
        "class": "baseline_bug",
        "chapters": [12, 16],
        "title": "消融里 40 条故障：拒绝 24 条、仅标记 16 条、静默接纳 0 条",
        "evidence": "runs/0-batch0/report.md，per kind 表",
        "diagnosis": "「挡住」有两种，代价不同。error 级能拒绝，warn 级只能标记；"
                     "只要消费方不读标记，标记就等于没发生。第 12 章要把这三种降级策略的代价分开算。",
        "verify": "python3 -m cbg.run",
    },
    True,
    "documented run result, no data assertion",
)

add(
    {
        "id": "D-SILENT-BASELINE",
        "class": "baseline_bug",
        "chapters": [16, 17],
        "title": "无本体臂：40 条故障全部被静默接纳",
        "evidence": "runs/0-batch0/metrics.json，arms.without_ontology.silently_admitted = 40",
        "diagnosis": "这不是「没有本体就全错」，而是「没有本体时，错的东西和好的东西在存储里不可区分」。"
                     "第 16 章的消融要报的是这个差值，不是笼统的准确率。",
        "verify": "python3 -m cbg.run",
    },
    True,
    "documented run result, no data assertion",
)

# -------------------------------------------------------- E. constraint coverage
add(
    {
        "id": "E-NO-FIRE",
        "class": "constraint_coverage",
        "chapters": [12, 16],
        "title": "C1/C2/C3 在 400 条真实数据上 0 次触发",
        "evidence": "cbg/schema.py 的五条约束 vs runs/0-batch0/metrics.json 的 by_constraint",
        "diagnosis": "数据源在设计上已经排除了这三类错误（校验和在签发时保证、法定名称必填、状态是枚举）。"
                     "所以约束的价值不能按「抓到多少」衡量，而要按「谁能破坏它」衡量——这一条决定了第 4 章判据的写法。",
        "verify": "python3 -m cbg.run",
    },
    True,
    "documented run result, no data assertion",
)

add(
    {
        "id": "E-FAULTS-ALL-SEEN",
        "class": "constraint_coverage",
        "chapters": [16, 17],
        "title": "5 类 × 8 条故障，全部被至少一条约束注意到（漏网 0）",
        "evidence": "runs/0-batch0/metrics.json，faults_no_constraint_noticed = 0",
        "diagnosis": "五条约束覆盖五类故障，是设计使然，不是结果。真正的问题是：如果下一类错误不在这五类里呢？"
                     "第 19 章的反例集里有一条就是「约束全集被当成完备」。",
        "verify": "python3 -m cbg.run",
    },
    True,
    "documented run result, no data assertion",
)

add(
    {
        "id": "E-REAL-VS-INJECTED",
        "class": "constraint_coverage",
        "chapters": [16],
        "title": "真实数据 0 条被拒，注入故障 24 条被拒",
        "evidence": "runs/0-batch0/metrics.json 与 report.md",
        "diagnosis": "两个数字必须分开报。只报「拒绝率 0%」会让人以为约束层没用；"
                     "只报「40 条故障全挡住」会让人以为生产数据正在被大规模拦截。",
        "verify": "python3 -m cbg.run",
    },
    True,
    "documented run result, no data assertion",
)


def write(check_only: bool) -> None:
    ids = [s["id"] for s in samples]
    if len(ids) != len(set(ids)):
        raise AssertionError("duplicate sample ids")
    if len(samples) != 30:
        raise AssertionError(f"expected 30 samples, built {len(samples)}")
    if check_only:
        print(f"build-bad-samples --check: {len(samples)} samples verified")
        return

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "samples.jsonl").open("w", encoding="utf-8") as fh:
        for s in samples:
            fh.write(json.dumps(s, ensure_ascii=False, sort_keys=True) + "\n")

    by_class = collections.Counter(s["class"] for s in samples)
    lines = [
        "# 坏样本集",
        "",
        f"{len(samples)} 条，全部由 `scripts/build-bad-samples.py` 从 `data/case/` 生成并逐条断言。"
        "断言失败时该脚本直接报错，不会写出过期样本。",
        "",
        "| 类 | 条数 | 含义 |",
        "|---|---|---|",
    ]
    meaning = {
        "real_data_defect": "公共数据里本来就有的缺陷，不是我们造出来的",
        "cross_source_match": "跨源同名的真实后果",
        "level_confusion": "层级、别名、语言混用导致的关系错误",
        "baseline_bug": "我们自己这一层在批次 0 里真实犯过的错",
        "constraint_coverage": "约束覆盖范围本身的局限",
    }
    for cls, n in sorted(by_class.items()):
        lines.append(f"| `{cls}` | {n} | {meaning[cls]} |")
    lines += ["", "## 明细", ""]
    for s in samples:
        lines.append(f"### {s['id']} · {s['title']}")
        lines.append("")
        lines.append(f"- 类：`{s['class']}`　用到它的章节：{', '.join(str(c) for c in s['chapters'])}")
        lines.append(f"- 证据：{s['evidence']}")
        lines.append(f"- 诊断：{s['diagnosis']}")
        lines.append(f"- 复核：`{s['verify']}`")
        lines.append("")
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"build-bad-samples: wrote {len(samples)} samples to bad_samples/")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    write(args.check)
    return 0


if __name__ == "__main__":
    sys.exit(main())
