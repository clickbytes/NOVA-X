# X09 report: hybrid gather-reduce engine vs matched PicoRV32

Date: 2026-12-06. Protocol: [X09_PROTOCOL.md](X09_PROTOCOL.md). CI run 47708103555 (ubuntu-26.04, oss-cad-suite 2026-12-06).
Raw: [bench](results/X09_bench.json), [mutants](results/X09_mutants.txt), [synthesis](results/X09_synth_stat.txt), [trace](results/X09_trace.json).
Baseline source: PicoRV32 commit ef203c2b0a3fb793280f5114941416c425c5b461, `picorv32.v` sha256 0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622 (ISC, `rtl/third_party`).

## Deviation (read first)
The engine, testbench and first results existed before the protocol was written, so no predictions were preregistered and none are
scored. The protocol's acceptance criteria were frozen before the first CI run. The baseline loop is hand-assembled RV32IM, not compiler
output, and the engine is a fixed-function unit for one kernel: the comparison favours specialisation by construction.

## D3 decision (trace evidence)
Four X04 kernel families show 1-2 loads, 0-2 ops and exactly one reduction per tuple, loads 40-49% of counted events
(index loads excluded). Chosen target: CSR multiply-accumulate gather-reduce. Guard engine not built.

## Results (measured, CI)
| Item | Result |
|---|---|
| Correctness | 500 matrices (5 families x 100): 0 wrong and 0 unfinished for engine, Pico fast and Pico small, against an independent C++ oracle |
| Total cycles | engine 187,028; Pico fast 1,561,366 (8.35x); Pico small 2,380,770 (12.73x) |
| Per-matrix ratio Pico fast / engine | 7.86 to 9.55 |
| Bus transfers | engine 77,947; Pico fast 404,891, of which 318,989 (78.8%) instruction fetches and 85,902 data |
| Engine mutants | 6/6 produce wrong results |
| Generic synthesis (Yosys, cell counts only) | engine 4,747; Pico fast 16,400; Pico small 9,685 |

## Analysis of what the gain is
With one 32-bit single-access bus every design needs 2 cycles per transfer. Pico's data-only transfers alone need 171,804 cycles; the engine takes 187,028
(1.09x that figure, and 1.20x its own 2 x 77,947 = 155,894 bus bound, the rest being non-bus state cycles). So the measured 8.35x comes from
removing instruction fetch and multi-cycle instruction execution, not from a new relational or memory mechanism. A conventional core with a
separate, free instruction memory, or a pipelined bus, would close most of the gap; that comparison was not run. The result supports only: a
specialised engine that is bus-bound beats a unified-bus scalar core running the same loop by about 8x in cycles on this kernel.

## Limits
Cycle counts under an assumed bus convention, not a measured SRAM. No timing, frequency, energy or area claim (generic cell counts are not
comparable across the engine's missing register file and pipeline features). No formal proof for the engine, only differential testing and mutants.
Arithmetic is modular uint32, not floating point. Engine setup is charged 6 cycles by convention. Only one kernel family; no REL-machine integration.

## Verdict
X09 accepted on criteria A-D, with the weaker evidence quality stated above. Core roadmap 10/12 (83.3%).
Next X10: frozen cross-domain benchmark suite; freeze the manifest, strong baselines and measurement platform first, and include a
Harvard / pipelined-bus conventional baseline so that H1-H5 are not decided by instruction fetch alone.

## Erratum (added 2026-12-06 during X10, before merge of X10)
The "Analysis" section said a conventional core with a free instruction memory "would close most of the gap" and that this was not run.
It was run in X10 (`tb_x09 --harvard`, zero-wait instruction port, same 500 matrices): Pico fast needs 1,264,556 cycles (engine 187,028, ratio 6.76x)
and Pico small 2,116,619 (11.32x). Removing instruction-fetch waits therefore explains about 19% of the Pico fast cycle count, not most of the gap;
the rest is multi-cycle instruction execution of a small non-pipelined core. The bus-bound argument for the engine itself is unchanged.
