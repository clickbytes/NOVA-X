# Status — X04

Fixed roadmap: implementation gates X00–X04 completed (5/12 = 41.7%); acceptance validation gates X00–X04 passed (5/12 = 41.7%). Validation means the declared gate acceptance tests, not external independent replication. X02 validates a finite correctness claim and records a negative performance result. X03 validates exact rational center-of-mass reduction in a bounded discrete model. X04 validates a bounded executable common descriptor interpreter for four kernel families.

| Component | State |
|---|---|
| Import | 17/17 blob hashes matched; clean checkout verified |
| Native REL C / ASM | Reproduced inherited campaign in NOVA-X CI twice; 20000 programs, 300874 comparisons, 0 divergence |
| Analytical cost model | Four tests passed; not calibrated |
| REL-QUOTIENT | Finite deterministic prototype; exhaustive bounded test passed; slower than direct interpreter in cost control |
| Mechanics reduction | Exact rational prototype; positive and negative controls passed; caller-declared guard |
| URF0 | Typed bounded interpreter; dense/CSR/affine and four kernel oracles passed; host-driven loops |
| DELTA, REFINE, RESOLVE | Not implemented |
| RTL / synthesis / ASIC | Not implemented |
| Independent performance superiority | Not demonstrated |

Evidence: [baseline](experiments/X00_X01_EVIDENCE.md), [X02 report](experiments/X02_REPORT.md), [raw output](experiments/results/X02.json). [X03 report](experiments/X03_REPORT.md), [raw output](experiments/results/X03.json). [X04 report](experiments/X04_REPORT.md), [raw output](experiments/results/X04.json). Next X05 dynamic graph/event incremental tests. Unresolved upstream questions remain NOVA's responsibility. Literature/novelty audit, strong cross-domain baselines and full research-boilerplate integration remain open. No release or hardware claim.
