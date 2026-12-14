# 附录 E · 标准与工具登记表（从正文生成并双向检查）

| 标准/工具 | 用来做什么 | 出现在多少页 | 标签 |
|---|---|---|---|
| ISO 17442 (LEI) | the identifier the whole case rests on: 20 characters, two check digits | 36 | cited only |
| GLEIF API and data terms | the source of the 400-record batch, and the licence that lets it be committed | 19 | checked |
| OFAC SDN and ALT lists | the second source; 19,635 listing entries and 240 alias rows | 14 | checked |
| JSON Schema 2020-12 | one of appendix B's five expressions, and the demonstration that it cannot compare fields | 12 | cited only |
| SHACL (W3C) | appendix B's delegation arm: a node shape whose comparison lives in SPARQL | 10 | cited only |
| OWL 2 and SWRL | appendix B's negative case: no cross-property comparison without SWRL | 12 | cited only |
| SPARQL 1.1 | the language SHACL delegates to, and chapter 9's aggregation comparison | 4 | cited only |
| Cypher | appendix B's property-graph arm: the comparison lives in WHERE | 2 | cited only |
| RDF 1.1 / Turtle | the serialisation both the SHACL shape and the OWL sketch are written in | 2 | cited only |
| Pydantic v2 | appendix B's host-language arm; not runnable here because the repo has no dependencies | 6 | cited only |

## 双向检查

- 登记了但正文没用：0 项
- 故意登记一条正文没用到的（OpenAPI 3.1）→ 检出 1 项：__planted__
- 正文用了但没登记：0 项

## 链接快照

- 快照 `standards/links.json` 覆盖 2 条；本次比对 200 的 2 条，失败 0 条，未收录 0 条。
