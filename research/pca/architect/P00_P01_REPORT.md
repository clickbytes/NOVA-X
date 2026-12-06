# PCA P00/P01 — Architect 0.1 results

Protocol: [P00_P01_PROTOCOL.md](P00_P01_PROTOCOL.md), committed before implementation as 54c42e9d951a49cbffe259b53606010d776f416a. Execution commit 1fe3c33b0b942d942174055373aaf3b577ea19f9 (clean architect tree), CPython 3.14.7 on Windows 10 19044; `python -m architect test` then `python -m architect sweep` from `research/pca`. Grid `PCA-P01-grid-0.1`, sha256 ea13cf8feececc4e3fa6a35067aae8af71a8a5ce0852138d1d9c6c4261467351. Raw output: [P01_rows.csv.gz](results/P01_rows.csv.gz) (27,000 rows; sha256 of the uncompressed CSV 529b26ef53bf98160795518430d2356386f0e078f447ed14edd9a3eef65c36bd), [P01_summary.json](results/P01_summary.json), [test log](results/P01_tests.txt). Records: PCA:I-0001, PCA:T-0001, PCA:T-0002, PCA:Q-0001.

Everything below is a consequence of the declared counting model. Nothing was measured; no time, energy, area or comparison with a conventional host is implied.

## Acceptance: pass

| Criterion | Result |
|---|---|
| 1. Registry and controls | 30 registered parameters, each with unit, type, range or enum, class, configuration point and dependencies; 36 negative controls (26 manifest, 10 runtime-request) each rejected with exactly the expected code; plan example, migrated draft and request demonstration accepted; literal plan translation and `pca-draft-0` rejected |
| 2. Grid | 13,500 rows per mode, 27,000 evaluations (budget 30,000), every row accepted or rejected with a code |
| 3. Conservation and hand values | 0 conservation violations in 26,925 accepted rows; all 15 hand-value checks reproduced |
| 4. Controls | f = 0 gives 0 active blocks for every accepted machine and pattern; f = 100 % activates all N blocks; touched/changed never below 1; overhead monotone in m (both modes) and in Gl (equal payload); 0 violations |
| 5. Independent oracle | byte-level placement (2,745 bank cases), payload fit, every subset of changed elements and every run offset on scaled-down machines, and closed-form recomputation of all 26,925 accepted rows (every integer exact, floats within 1e-9) agree |
| 6. Fronts | fast nondominated filter equals brute-force pairwise dominance in all 120 scenarios and all 120 granularity fronts |
| 7. Determinism | identical rows and summary on a second in-process run and on `sweep --check`; [CI run 47683939120](https://github.com/clickbytes/NOVA-X/actions/runs/47683939120), job 146191119149 (CPython 3.14.4, Linux x86-64, glibc 2.43) reproduced rows sha256 529b26ef… from the committed Windows-generated file with no differences, and passed all 26 tests |

## Predictions against results

| # | Prediction (frozen) | Result |
|---|---|---|
| 1 | 0 rejections equal payload; 75 equal physical (4 GiB, 64 banks, 64 MiB); W-IDLE-ENGINES 210 / 300 | Correct, exactly |
| 2 | Equal payload O1 = m/Gl; equal physical not monotone in Gl, 64 MiB blocks strand 25–50 % of small banks | Correct: non-monotone in all 60 (capacity, banks, m) series; 64 MiB with 3 blocks per bank loses 25 %, with 1 block 50 % |
| 3 | Random 8 B at 1 %: no O1 <= 1 % candidate below O2 70; O2 minimizer moves from 64 B (f <= 10 %) to 64 MiB (f >= 50 %) | Correct: minimum 72.94 (1 KiB/8 B); minimizer 64 B at 1, 5, 10 %, 64 MiB at 50, 100 % |
| 4 | Budgeted selections (table below) and held-out regret 1.0 everywhere | **Partly wrong**: 4 of 6 (budget, references) cells wrong for some or all capacities; regret > 1 in 36 of 72 selections, up to 1.70 |
| 5 | Engine dimension a monotone trade; with few active blocks extra engines dominated | Correct: all 9 engine totals on every one of 400 F2 fronts; for 64 MiB blocks, contiguous 1 % at 4 GiB (2 active blocks) only the 4-engine machine is nondominated |
| 6 | Five-objective sets large; DC-1 does not fit 8 B | Correct: 75–477 of up to 675 candidates nondominated (36.8 % overall); all 8,975 accepted 8 B rows cannot hold DC-1 |

### Budgeted selection (DC-0, equal payload; equal physical chose the same block and metadata in all 36 cases)

| Overhead budget | Min refs | 4 GiB | 16 GiB | 32 GiB | 64 GiB | Predicted | Held-out best, geometric-mean regret |
|---|---|---|---|---|---|---|---|
| 0.1 % | 0 | 64 KiB/8 B | 64 KiB/8 B | 64 KiB/8 B | 256 KiB/8 B | 16 KiB/8 B, wrong | 16 KiB/8 B, 1.151–1.169 |
| 0.1 % | 1 or 4 | 64 KiB/32 B | 256 KiB/32 B | 256 KiB/32 B | 256 KiB/32 B | 64 KiB/32 B, right at 4 GiB only | 64 KiB/32 B, 1.0 at 4 GiB, 1.016 otherwise |
| 1 % | 0 | 1 KiB/8 B | 1 KiB/8 B | 1 KiB/8 B | 1 KiB/8 B | right | same, 1.0 |
| 1 % | 1 or 4 | 64 KiB/32 B | 256 KiB/32 B | 256 KiB/32 B | 256 KiB/32 B | 4 KiB/32 B, wrong | 4 KiB/32 B, 1.674–1.700 |
| 10 % | 0 | 256 B/8 B | 256 B/8 B | 256 B/8 B | 256 B/8 B | right | same, 1.0 |
| 10 % | 1 or 4 | 1 KiB/32 B | 1 KiB/32 B | 1 KiB/32 B | 1 KiB/32 B | right | same, 1.0 |

Why the prediction failed: it assumed smaller blocks always win at low activity. With 8 B random updates at f >= 1 %, a block of 4 KiB or more is almost surely active (probability >= 0.994), so touched/changed saturates near (1/f)(1 + m/Gl) and coarser blocks then win by touching fewer descriptor bytes, until the contiguous worst-offset penalty grows as Gl approaches the run length (41 MiB at 4 GiB, 164 MiB at 16 GiB at f = 1 %). Under the reference requirement this puts the training optimum at 64 KiB (4 GiB) or 256 KiB (>= 16 GiB). The held-out 256 B clustered pattern is not saturated at 4 KiB, so its optimum is the finest feasible block, and the training choice is 1.7x worse there. One equal-physical case (4 GiB, 1 %, r = 0) differs only in bank count, with a product ratio 1 + 2e-16.

![Granularity fronts](results/charts/p01_granularity_fronts_equal_payload_16GiB.svg)

![Equal physical stranding](results/charts/p01_equal_physical_stranding.svg)

![Engine trade](results/charts/p01_engine_trade_256KiB_32B.svg)

## What works

- A manifest format whose every parameter has unit, range, mutability class and dependencies, and a validator that rejects impossible or overcommitted machines and runtime requests that would need absent hardware, including the proposal's example: its literal translation is rejected (mesh without size, no descriptor convention, adaptive granularity without a reservation).
- An exhaustive, reproducible analytical sweep with exact integer accounting and an independent oracle.
- Concrete counting-model findings: (a) under 8 B random activity at f >= 1 %, no block size combines <= 1 % overhead with fewer than 72.9 touched bytes per changed byte; (b) the best block size depends on the locality pattern, and a choice tuned on one mix can be 1.7x worse on a held-out mix; (c) co-located metadata makes bank size and block size interact: 64 MiB blocks waste 25–50 % of small banks; (d) without an engine cost model every engine count is a trade, so P01 cannot recommend an engine ratio.

## What does not, and limitations

- No single sweet spot: five-objective fronts keep 37 % of candidates; selections are a function of the declared budget, reference requirement and workload mix.
- Touched bytes are a lower bound (no dispatch, queues, messages, write-back, contention); engines have no area, power or throughput model; descriptor widths are illustrative conventions; workloads are three synthetic patterns; equal-payload and equal-physical results are separate.
- No host or hybrid baseline, so nothing here supports PCA:C-0002 (active-memory advantage). The held-out regret is analytical motivation for PCA:C-0003 (adaptive granularity), not evidence.
- The grid was seen in development runs while the implementation was being tested, before the recorded run; the protocol and predictions were not changed (they were committed first).

## Issues found during implementation (fixed before the recorded run)

- The oracle found `hotspot_ub` one block high in some clustered rows: for k = 1 the model computed 1 − (den − num)/den, which rounds above an exactly integral N·f before `ceil`. Fixed by computing N·num/den in one correctly rounded division.
- The validator first enforced list uniqueness on mesh dimensions, rejecting `[5, 5]`; uniqueness is now an explicit registry property.
- Two test-side errors (oracle log1p at f = 1; a wrong expected case count) were corrected.

## Decision and next

P00 and P01 accepted for validation and analytical accounting (PCA track; core roadmap unchanged at 6/12, next core gate X06). PCA:T-0001 and PCA:T-0002 closed; PCA:Q-0001 partly answered for the counting model. New PCA:Q-0006 records the locality-dependent selection regret. Next PCA step per PLAN.md: P02, bounded microcode/event reference semantics with a full-state oracle (PCA:T-0003), then P03 trace costs (dispatch, queues, messages) that P01 omits and that may move the selected block sizes.
