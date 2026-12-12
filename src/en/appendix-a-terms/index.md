<!-- status: draft -->
# Appendix A Terms Across Three Traditions

Philosophy, the semantic-web standards, and the engineering vocabulary used to put
the same objects inside an LLM application are talking about one set of things.
This table does one job: say which two words name the same object, and which two
only look alike.

| Chinese | English | What it pins down |
|---|---|---|
| 契约层 | contract layer | The role the ontology actually plays: it constrains what may be written and what can be read back |
| 本体 | ontology | An explicit, machine-readable specification of a domain's concepts, relations and constraints |
| 术语层 | TBox | Classes, relations and axioms: which kinds of thing exist in this domain |
| 断言层 | ABox | The instances: this contract is one instance of the class Contract |
| 受控词表 | controlled vocabulary | Terms and aliases only, no properties, no constraints: lighter than an ontology, and it cannot catch structural errors |
| 分类法 | taxonomy | Only parent-child relations; without constraints it usually does not earn the word ontology |
| 约束 | constraint | An assertion a machine can judge true or false, e.g. the effective date is not later than the expiry date |
| 校验 | verification | Applying constraints to a candidate output to decide whether it may be committed |
| 抽取 | extraction | Turning what a document says into structured triples, with the source span kept |
| 来源跨度 | source span | Where in the source a claim comes from, so a human can check it |
| 实体解析 | entity resolution | Deciding whether two mentions name the same thing |
| 消融 | ablation | Removing a layer and measuring again, to show the layer was doing work |
| 拒答 | refusal | The output when validation fails and nothing can be downgraded: say you do not know, rather than produce a plausible answer |
| 退出条件 | exit criteria | Written in advance: the conditions that trigger removing the ontology |

One confusion keeps recurring: **in engineering the ontology is a contract, not a
knowledge source**. So "query the ontology" usually means one of two different
things - query its TBox (which classes exist) or its ABox (which instances exist) -
and collapsing them breaks every interface designed after that sentence.
