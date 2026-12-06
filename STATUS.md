# Status — X08

Fixed roadmap: implementation gates X00–X08 completed (9/12 = 75.0%); acceptance validation gates X00–X08 passed (9/12 = 75.0%). Validation means the declared gate acceptance tests, not external independent replication. X02 validates a finite correctness claim and records a negative performance result. X03 validates exact rational center-of-mass reduction in a bounded discrete model. X04 validates a bounded executable common descriptor interpreter for four kernel families. X05 validates exact dynamic reachability and additive DAG propagation, with measured positive and negative cost regimes. X06 validates a certified, online, error-budgeted support truncation for a linear symmetric stencil, with measured savings over the exact cone and a measured recovery cost. X07 validates a calibrated cost-aware selector with held-out evaluation: it beats fixed policies on the heat catalog and is not supported on the graph catalog. X08 validates a strict six-opcode RTL core against the C reference (1,182,755 compared steps, 0 divergences, 8/8 RTL mutants caught) with an inductive proof of listed properties; no timing or area claim.

| Component | State |
|---|---|
| Import | 17/17 blob hashes matched; clean checkout verified |
| Native REL C / ASM | Reproduced inherited campaign in NOVA-X CI twice; 20000 programs, 300874 comparisons, 0 divergence |
| Analytical cost model | Four tests passed; not calibrated |
| REL-QUOTIENT | Finite deterministic prototype; exhaustive bounded test passed; slower than direct interpreter in cost control |
| Mechanics reduction | Exact rational prototype; positive and negative controls passed; caller-declared guard |
| URF0 | Typed bounded interpreter; dense/CSR/affine and four kernel oracles passed; host-driven loops |
| DELTA | Separate graph and DAG prototypes; exhaustive finite controls and cost measurements passed; not integrated into URF |
| REFINE | Linear symmetric 1D stencil only; certified support truncation with online events and replay passed 39,216 cases plus mutation-power check; spatial coarsening not attempted; strictly dominated by cached Green kernel for repeated homogeneous queries |
| RESOLVE | Catalog selection over X05/X06 candidates with held-out regret, fallback and invalidation; helps on the heat catalog (geomean regret 1.05), not on the graph catalog (probing loses to a fixed choice); wall-clock noisy |
| RTL / synthesis / ASIC | Not implemented |
| Independent performance superiority | Not demonstrated |

Evidence: [baseline](experiments/X00_X01_EVIDENCE.md), [X02 report](experiments/X02_REPORT.md), [raw output](experiments/results/X02.json). [X03 report](experiments/X03_REPORT.md), [raw output](experiments/results/X03.json). [X04 report](experiments/X04_REPORT.md), [raw output](experiments/results/X04.json). [X05 report](experiments/X05_REPORT.md), [raw output](experiments/results/X05.json). [X06 report](experiments/X06_REPORT.md), [raw output](experiments/results/X06.json). [X07 report](experiments/X07_REPORT.md), [raw output](experiments/results/X07.json). [X08 report](experiments/X08_REPORT.md), [raw output](experiments/results/X08_diff.json). Next X09 hybrid engine. Unresolved upstream questions remain NOVA's responsibility. Literature/novelty audit, strong cross-domain baselines and full research-boilerplate integration remain open. No release or hardware claim.

## Separate PCA track

[Parametric Computer Architecture](research/pca/README.md) recorded as conceptual research: physical/configurable/dynamic parameters, active memory, tile/fabric, system software and joint RESOLVE optimization. [Architect 0.1](research/pca/architect/README.md) (2026-12-06): P00 manifest validator and P01 analytical active-memory sweep passed preregistered acceptance ([report](research/pca/architect/P00_P01_REPORT.md)): 27,000 rows, exact capacity accounting, independent oracle, 36 negative controls; one prediction partly wrong (budgeted block-size selections, held-out regret up to 1.70x). Counting model only: no simulation, timing, energy, area or host comparison. Next PCA step P02 microcode reference. PCA-local records follow adapted boilerplate templates; full validator integration remains open. Core roadmap now 9/12 (X08 accepted), next X09; PCA remains separate.
