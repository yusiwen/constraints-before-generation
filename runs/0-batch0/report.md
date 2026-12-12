# Batch 0 · arm `with_ontology`

- records: 400
- admitted: 228  flagged: 172  refused: 0  dropped: 0
- violations: 172 {'C5': 172}
- listing matches visible to queries: 12
- silent-admission share: 0.5700
- 0.009 ms/record median, p95 0.019 ms

## Ablation on injected faults

| arm | faults | silently admitted | refused | flagged |
|---|---|---|---|---|
| without ontology | 40 | 40 | 0 | 0 |
| with ontology | 40 | 0 | 24 | 16 |

Faults that no constraint noticed: 0

### Per kind (with ontology)

| kind | n | silent | refused | flagged |
|---|---|---|---|---|
| cardinality | 8 | 0 | 8 | 0 |
| cross-field | 8 | 0 | 0 | 8 |
| range | 8 | 0 | 8 | 0 |
| temporal | 8 | 0 | 0 | 8 |
| type | 8 | 0 | 8 | 0 |

