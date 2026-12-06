# X05 — REL-DELTA results

Protocol: [X05_PROTOCOL.md](X05_PROTOCOL.md), committed before implementation as f0b78116159d7399f9903b48fd16bd44b5e4f4d1. Execution commit 1198951e64720c067fd7da2a596a0b52a7b4cea2. [CI run 47664638855](https://github.com/clickbytes/NOVA-X/actions/runs/47664638855), job 146129712846. [Raw output](results/X05.json).

Acceptance: pass for bounded graph and event correctness; 9216 graph update cases (82944 closure cells per method), 8192 DAG update cases, 5 invalid requests rejected. All assertions passed. The graph reverse reachability index correctly handles deletion even with cycles because it recomputes affected sources rather than decrementing path counts. The event queue respects topological order and suppresses duplicate dirty work.

## Timing and costs

Five repetitions, median of 64 updates per batch on 128 nodes; Python on GitHub Actions. Setup measured separately; verification outside timed region. Ratio >1 means DELTA faster. Full raw timing, logical counts, cache sizes and estimated setup break-even versus full recomputation are in JSON.

| Workload | Full updates ms | Affected/arithmetic ms | DELTA ms | Full/DELTA | Baseline/DELTA |
|---|---:|---:|---:|---:|---:|
| graph local | 24.279 | 1.897 | 2.532 | 9.587 | 0.749 |
| graph chain | 163.676 | 10.967 | 21.332 | 7.673 | 0.514 |
| graph cycle | 263.265 | 263.319 | 351.346 | 0.749 | 0.749 |
| event local | 2.375 | 1.301 | 0.986 | 2.409 | 1.320 |
| event chain | 2.343 | 3.624 | 7.777 | 0.301 | 0.466 |
| event star | 2.334 | 3.413 | 8.133 | 0.287 | 0.420 |


The candidate is not guaranteed to beat a domain-specific incremental baseline. Reverse index maintenance and heap scheduling can outweigh reduced work, particularly with global invalidation. Logical storage excludes Python overhead and shared adjacency. Timing is descriptive, not an external benchmark; no ASIC or energy claim. Graph affected-source and additive arithmetic baselines are credible simple comparators but not state-of-the-art algorithms. The additive event baseline shares the direct topological oracle for initialization, and correctness compares values independently of candidate propagation. No novelty or 80% application coverage established. These are separate prototypes, not integrated URF execution.

Decision: X05 accepted for correctness and cost reporting, not for universal speedup. Next X06: observable-directed heat/stencil reduction, a priori full-horizon error bounds, rare-event negative controls and accounted fallback/recovery. Preserve exact baseline and do not claim approximate reduction before measuring it.
