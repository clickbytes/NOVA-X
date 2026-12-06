# X05b report: stronger dynamic transitive-closure baseline

Date: 2026-12-07. Protocol with predictions: [X05B_PROTOCOL.md](X05B_PROTOCOL.md), committed before code. CI run 47717620461. Raw: [results/X05B.json](results/X05B.json).

## Correctness
14,016 update cases (9,216 exhaustive three-node cases plus 4,800 random seven-node updates) against Floyd-Warshall after every update: 0 mismatches for the bitset-reuse baseline. The X05 implementations were imported unchanged and
checked again per update on the timing workloads.

## Timing (median of 5, 64 updates, 128 nodes, ms; CI)
| Workload | X05 affected | REL-DELTA | bitset-reuse | affected / bitset | DELTA / bitset |
|---|---:|---:|---:|---:|---:|
| local | 1.535 | 2.126 | 0.568 | 2.7 | 3.7 |
| chain | 9.398 | 17.288 | 0.551 | 17.1 | 31.4 |
| cycle | 217.698 | 295.812 | 53.355 | 4.1 | 5.5 |
| random sparse (new) | 158.661 | 164.604 | 0.609 | 260.3 | 270.1 |

Predictions: P1 (faster than REL-DELTA everywhere) held; P2 (>= 2x over affected on local, chain, random; not slower on cycle) held; P3 (storage not larger) held by the numbers below, with a unit caveat.

## Interpretation
On these Python workloads the REL-DELTA graph path is dominated by a plain bit-parallel closure that keeps no reverse index. X05 already reported that DELTA beat full recompute but not the simple affected-source baseline on some workloads;
X05b shows it is also 3.7x to 270x slower than a stronger practical baseline here. This weakens the graph-reachability evidence for REL-DELTA as an advantage; it does not touch the X05 correctness result or the additive-DAG event path, which was not re-examined.

## Limits
Storage numbers use different units (bitset 64-bit words versus DELTA set entries) and are not byte-comparable; they show the bitset needs no per-entry set overhead, nothing more. Python big-int speed drives the baseline; there is no C implementation and no comparison
with Italiano, Roditty-Zwick or Henzinger-King algorithms. 128 nodes only. Shared-runner timing noise (the local run gave the same ordering).

## Status effect
No gate count changes. Open question recorded for REL-DELTA: whether any dynamic-graph workload exists where the reverse-index approach beats bitset-reuse; X05b found none among four.
