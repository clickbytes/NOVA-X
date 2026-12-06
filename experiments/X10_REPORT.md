# X10 report: frozen cross-domain pilot suite, H1-H5 reported independently

Date: 2026-12-06. Protocol and manifest were committed before any code or measurement ([protocol](X10_PROTOCOL.md), [manifest](X10_MANIFEST.json)). CI run 47712228547
(ubuntu-26.04, Python 3.14.7, gcc -O2, oss-cad-suite 2026-12-06). Raw: [suite](results/X10_suite.json), [mutants](results/X10_mutants.txt), [Harvard-style Pico](results/X10_harvard.json).

## What was run
24 frozen categories; 6 are expressible by the mechanical rule (all required operations exist in URF0): C01 BFS, C02 triangle count, C03 implication closure,
C05 spring network, C14 sparse Hamiltonian apply, C18 1D FDTD. 205 cases (small, scalable, held-out), each checked against an independent Python oracle; all
scalable and held-out cases also checked against a native C baseline (gcc -O2, kernel time only, best of 5). The other 18 categories were not implemented in any form.

## H1-H5 (each on its own)
| Hypothesis | Target | Measured | Status |
|---|---|---|---|
| H1 soundness | no wrong accepted result | 205/205 cases match their oracle; native baseline agrees on all its cases; 18/18 rule probes rejected by URF0; 5/5 URF0 mutants detected | holds for this pilot (finite cases, not a proof) |
| H2 coverage | >= 20/24 categories | 6/24 (25%) | not met |
| H3 parity (<= 1.25x native) | >= 20/24 | 0/24; URF0 Python interpreter is 1,705x to 27,995x slower than native C on the largest scalable case of each executable category | not met |
| H4 specialisation (>= 2x or <= 0.5x energy) | >= 3 categories | 0 categories; energy not measured | not met, energy not tested |
| H5 architecture | engine beats conventional hardware on the same reductions | gather-reduce engine vs PicoRV32 on 500 matrices: 6.76x fewer cycles than fast Pico with a zero-wait instruction port, 8.35x on the shared bus (11.3x / 12.7x vs the small Pico) | supported only against a small non-pipelined core, one loop shape |

Per-category ratio URF0/native (largest scalable case): C01 5,820; C02 10,955; C03 1,705; C05 12,714; C14 8,223; C18 27,995.

## Reading the results
- H3 and H4 measure the Python reference interpreter, which was never meant for speed. They refute these pilot targets for that implementation. They say nothing about a native or hardware URF
  executor; that comparison was not built.
- H5 is the only architecture-level evidence. Against a hypothetical 1-IPC pipelined core the engine's advantage on this loop is bounded: the engine spends 6 bus cycles per nonzero
  (3 accesses at 2 cycles each); a 1-IPC core running the same 10-instruction loop needs about 10 cycles, i.e. at most about 1.7x, and a loop that fits in 6 instructions would be bus-bound
  like the engine. This bound is analytic and was not simulated, so H5 is not established against any stronger conventional core.
- The X09 analysis claimed most of the engine's advantage was removed instruction fetch. The Harvard-style run shows it is about 19% of Pico fast cycles (corrected in the X09 report).
- Algorithmic speedups (X06 2.85x over the exact cone, X05 mixed regimes) belong to other gates and are not counted here.

## Limits
Pilot of 6 of 24 categories with one representative each, 1D and sparse kernels only. The expressibility rule checks only that URF0 lacks an operation (probes use the first missing
operation); a cleverer encoding using only available operations (for example Newton division) could cover more categories, so H2 is a lower bound for the current interpreter, not for the idea.
No GPU, SIMD library or GraphBLAS baseline; no energy measurement; best-of-5 timing on a shared CI runner; native time excludes file parsing and favours the baseline; URF0 time includes descriptor
construction and host loop control. C01 and C03 share the same reachability descriptor, so they are not independent evidence of coverage. Integer-analogue mapping from categories to X09 loop shapes is by shape only.

## Verdict
X10 accepted as a reporting gate: the suite is frozen and runs end to end in CI, negative controls and a native baseline are included, and H1-H5 are reported separately.
The hypotheses beyond soundness are not met in this pilot. Core roadmap 11/12 (91.7%). Next X11: open-PDK physical design estimate (timing, area, energy accounting) for the strict RTL and the engine, without fabrication assumptions.
