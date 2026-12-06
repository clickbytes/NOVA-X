# X11 protocol: open-PDK synthesis-level physical estimate

Frozen before any X11 run. Scope is a pre-layout estimate with open tools and the open SkyWater sky130 high-density library; no fabrication is assumed or implied.

## Question
What area, combinational critical-path delay and first-order dynamic-energy accounting do the strict RTL core (X08), the gather-reduce engine (X09) and the two PicoRV32
baselines (X09) have when mapped to sky130_fd_sc_hd, and what do these numbers allow us to say about the X09 comparison?

## Flow (identical for all designs)
Yosys 2026-12-06 suite: `read_verilog; synth -flatten; dfflibmap -liberty L; abc -liberty L -D T; opt_clean; stat -liberty L`, with T = 4000 ps and T = 10000 ps.
L = `sky130_fd_sc_hd__tt_025C_1v80.lib` from OpenROAD-flow-scripts commit e11f4f16fdaebaffdf01d8214e57a2c7043f4f8b (sha256 recorded by CI).
Delay: ABC `stime` after mapping (combinational delay between register/port boundaries, no wire load, typical corner 25 C 1.8 V).
Designs: `rel_core` (formal-free configuration, no FORMAL define), `gre`, `picorv32` fast (ENABLE_FAST_MUL, BARREL_SHIFTER, no counters/IRQ), `picorv32` small (ENABLE_MUL, no counters/IRQ).

## Metrics
Mapped cell count, flip-flop count, cell area in um^2 (liberty), mapped combinational critical delay (ps), and the optimistic frequency bound 1/delay.
Energy accounting: C_in = sum over mapped cells of liberty input-pin capacitance (lower bound: no wires, no output or clock-tree capacitance);
E_cycle(alpha) = alpha * C_in * V^2 with V = 1.8 V and alpha in {0.05, 0.1, 0.2} (assumed, not measured switching factor, same for every design).
Energy per task = X09 cycles (shared-bus and zero-wait-instruction-port totals) x E_cycle, reported only as a ratio between designs at equal alpha.

## Predictions (written before running)
P1: area ordering engine < Pico small < Pico fast (generic cell counts 4,747 / 9,685 / 16,400 suggest it).
P2: the X08 core has a smaller combinational delay than the engine (no 32x32 multiplier in it).
P3: energy-per-task ratio Pico fast / engine at equal alpha exceeds 1 (fewer cycles and fewer cells).
Predictions that fail are reported as failures.

## Acceptance
A: all four designs map and report at both targets without tool errors. B: area, delay, cell and flip-flop counts reported with predictions scored. C: energy accounting reported only as an
assumption-labelled ratio, never as a measured energy. D: limits stated. The gate passes on completeness and honesty of this estimate, not on hitting a target.

## Known limits (frozen)
No placement, routing, clock tree, wire parasitics, hold fixing, power grid, IR drop, DRC/LVS or signoff STA (OpenROAD/OpenSTA not used; not available in the pinned suite). Delay excludes clk-to-Q
and setup, so it is optimistic. No SRAM or ROM macro area: the designs' memories are outside the estimate (the X08 relation/register arrays are mapped as flip-flops, which inflates that design).
Switching activity is assumed, not simulated. The engine and the Pico cores are different functions, so equal-alpha ratios are accounting, not a verified energy claim. Energy to solution is therefore
not tested (HYPOTHESIS H4 energy remains untested).
