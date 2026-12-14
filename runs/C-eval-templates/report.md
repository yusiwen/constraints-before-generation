# 附录 C · 四张模板与本仓库的实测行

评测表：32 行（第 12 章那个 4 × 2 网格，两个分母并排）。
归因表：30 行，分布 {'data': 7, 'ontology': 17, 'implementation': 6, 'model': 0}。

## 模板自检

```text
eval table:        32 rows, 1 problem(s)
attribution table: 30 rows, 0 problems, {'data': 7, 'ontology': 17, 'implementation': 6, 'model': 0}
definitions table:  3 rows, 0 problems
```


- 评测表问题：1 条
  - warning: rows carry 2 denominators (faults, real) over 32 arms that re-judge the same records; pooling them would report 5440/7040 = 77.3%, which is a rate of neither population
- 归因表问题：0 条
- 口径表问题：0 条
- 模板文件：attribution-table.md, definitions-table.md, degradation-matrix.md, eval-table.md

## 故意弄坏的三种表，各自被抓到

- **sum**：sum: row 1 (accept/accept on faults) counts add to 41, records says 40
- **rate**：rate: row 1 (accept/accept on faults) says 107.0%, its counts say 100.00%
- **evidence**：evidence: row 1 (A-RU) has no evidence
