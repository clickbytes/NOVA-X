# X05b protocol: stronger dynamic transitive-closure baseline for REL-DELTA

Frozen before any X05b code or run. X05 compared REL-DELTA (reverse reachability index) only with full recompute and a simple affected-source BFS, and its report states that these are
not state-of-the-art comparators. X05b adds one stronger practical baseline and re-asks the X05 timing question on the identical workloads.

## Baseline "bitset-reuse"
Rows are Python integers used as bitsets. Insert (u,v): for every x whose row contains u, `row[x] |= row[v]` (exact for closure). Delete (u,v): sources A = {x : u in row[x]}; each affected source
runs a DFS restricted to A and ORs in the exact, unchanged rows of unaffected neighbours instead of expanding them. No reverse index is kept. Correctness is judged against the same Floyd-Warshall oracle as X05.

## Cases and workloads
Correctness: all 512 three-node graphs x 18 single-edge updates (as X05) plus 400 random 7-node graphs with 12 random updates each, seed 20261206 (splitmix64), compared with Floyd-Warshall after every update.
Timing: the X05 graph workloads (local, chain, cycle; 128 nodes; 64 alternating insert/delete updates of edge 7->8), five repetitions, median, same Python and runner, run in the same process as the X05 `affected` and `delta` implementations (imported unchanged).
Added workload: random sparse graph, 128 nodes, out-degree 2, 64 random edge toggles (seed 20261206), to avoid conclusions tied only to chain/cycle shapes.

## Predictions (written before the run)
P1: bitset-reuse is faster than REL-DELTA on every one of the four workloads (bit-parallel row updates and no index maintenance).
P2: bitset-reuse is at least 2x faster than the X05 affected-source baseline on the local, chain and random workloads, and not slower on cycle.
P3: bitset-reuse storage (one int per node, bits counted) is no larger than the DELTA logical entries on every workload.

## Acceptance
Zero mismatches with the oracle in all correctness cases; timings and predictions reported with failures stated; conclusion limited to these workloads. The result may show that REL-DELTA's graph path is dominated; that is a valid
and reportable outcome and changes no gate count.

## Limits (frozen)
Python timing on a shared runner, 128 nodes, one edge toggled in three workloads; no C implementation; bitsets rely on CPython big-int speed and do not model hardware. Not a comparison with Italiano, Roditty-Zwick or Henzinger-King algorithms, which were not implemented.
