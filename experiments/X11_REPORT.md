# X11 report: open-PDK synthesis-level estimate (sky130hd)

Date: 2026-12-07. Protocol: [X11_PROTOCOL.md](X11_PROTOCOL.md), frozen before the first run. CI run 47715008656 (ubuntu-26.04, oss-cad-suite 2026-12-06).
Raw: [estimate](results/X11_estimate.json), [liberty hash](results/X11_liberty.sha256). Library: `sky130_fd_sc_hd__tt_025C_1v80.lib`, OpenROAD-flow-scripts commit
e11f4f16fdaebaffdf01d8214e57a2c7043f4f8b, sha256 ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9. The flow excludes the same low-power-domain and probe cells as the ORFS sky130hd platform.

## What this is
Yosys + ABC mapping of four designs to the open library, with area from the liberty cell areas, combinational delay from ABC `stime`, and an input-capacitance energy accounting. It is not
place-and-route: OpenROAD and OpenSTA were not available in the pinned toolchain, so there is no placement, routing, clock tree, parasitics or signoff timing.

## Results (CI, T = 10000 ps; T = 4000 ps gave identical numbers)
| Design | Cells | Flip-flops | Area (um^2) | Comb. delay (ps) | Freq. upper bound | Input cap (fF) | Energy/cycle at alpha 0.1 (pJ, accounting) |
|---|---:|---:|---:|---:|---:|---:|---:|
| X08 rel_core (strict RTL) | 5,418 | 1,451 | 68,565 | 12,881 | 77.6 MHz | 36,849 | 11.94 |
| X09 gather-reduce engine | 4,314 | 199 | 29,700 | 9,887 | 101.1 MHz | 27,773 | 9.00 |
| PicoRV32 fast | 11,667 | 1,630 | 116,437 | 14,393 | 69.5 MHz | 80,168 | 25.97 |
| PicoRV32 small | 6,299 | 1,759 | 84,635 | 10,726 | 93.2 MHz | 44,182 | 14.32 |

The delay targets of 4 ns and 10 ns are below the achieved delays, so ABC returned the same mapping for both; the flow is not timing-driven in any useful sense here, and the delays reflect
naive ripple-style arithmetic from Yosys `synth`.

Energy accounting (assumption, not measurement): with equal switching factor and supply, task energy follows cycles x input capacitance. Using the X09 cycle totals the ratio Pico fast / engine
is 24.1 (shared bus) and 19.5 (zero-wait instruction port); Pico small / engine is 20.3 and 18.0. These ratios do not depend on alpha or on the supply, but they depend entirely on the assumption that
both designs switch the same fraction of their capacitance per cycle, which was not simulated.

## Predictions scored
- P1 area engine < Pico small < Pico fast: held (29,700 < 84,635 < 116,437 um^2).
- P2 X08 core combinational delay below the engine's: FAILED (12.9 ns versus 9.9 ns). The core's 64-bit counters and 128-entry relation read/write muxing dominate.
- P3 energy-per-task ratio Pico fast / engine above 1: held, as accounting only.

## What can and cannot be said
Said: on the same open library and the same unoptimised Yosys flow, the specialised engine maps to about 0.26 of Pico fast's area and about 0.35 of Pico small's, with a lower input
capacitance; the strict REL core's area is dominated by its register and relation arrays held in flip-flops (1,451 of its cells).
Not said: any frequency, power or energy-to-solution figure for a laid-out chip. The delays exclude clk-to-Q and setup and the wire load is none, so the frequency bounds are optimistic; memories
(SRAM) are outside the estimate, and a real macro for the 656-byte REL state or the program memory would change the area picture. H4 energy remains untested.

## Verdict
X11 accepted on criteria A-D as a pre-layout estimate. Core roadmap 12/12 gates reached on their documented acceptance criteria. Follow-up that would turn this into a physical result: run OpenROAD/OpenSTA
flows on these netlists with a real clock constraint, hold and clock-tree effects, and simulate switching activity from the X09 testbench.
