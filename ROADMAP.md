# Research roadmap — fixed initial gates

Report implementation and validation independently. Each gate has equal weight (1/12); count only after its acceptance criterion passes. Planning and inherited upstream results do not count as independently completed experiments. Current validated gates: 10/12 (X00–X09; see STATUS.md). Any change to denominator requires a documented decision; report old and new counts.

| Gate | Implementation / acceptance criterion |
|---|---|
| X00 | Bootstrap source provenance and research plan; verify import hashes and reference commands in a clean clone |
| X01 | Reproduce ASM-002 C/ASM campaign and independent workload oracles, log toolchain and hashes |
| X02 | Finite automata: exact observable quotient, backward partition refinement, brute-force oracle; exhaustive bounded test and setup break-even |
| X03 | Exact rational center-of-mass reduction; uniform-force positive controls, nonuniform force and internal observable negative controls |
| X04 | URF reference interpreter: typed dense/CSR/affine domains, gather/apply/reduce/snapshot; independent BFS, GEMM, stencil and pair-force oracles |
| X05 | REL-DELTA: dynamic graph and event tests vs full recompute and strong incremental baselines |
| X06 | REL-REFINE: goal-oriented heat/stencil reduction, full-horizon error, adversarial rare events, recovery costs |
| X07 | RESOLVE: bounded catalog selection, cost model calibration, fallback and invalidation; held-out inputs |
| X08 | Strict six-opcode RTL, differential transition/error checks against C, formal assertions, generic synthesis |
| X09 | Hybrid iterator/gather/reduce or guard engine RTL guided by trace evidence, compare against matched conventional architecture |
| X10 | Frozen cross-domain benchmark suite, report H1-H5 independently, include negative controls and strong baselines |
| X11 | Open-PDK physical design estimate, timing, area and energy accounting; no fabrication assumed |

Do not expand ISA until evidence warrants it. Run on existing PC using C/Python, WSL2, Verilator/Icarus, Yosys and optional OpenROAD. No hardware purchases required for simulation; physical silicon validation is outside the initial plan.

## Longer horizon

Physics progression: classical mechanics and reaction networks first; molecular dynamics, materials and multiscale coupling next; quantum toy models and sparse operators only after validated numerical contracts. No claim to derive atoms from elementary particles in one universal simulation. The 24 categories and six architecture variants remain in the imported research plan.

## Reporting template

- Question, preregistered prediction and falsifier.
- Implementation changes, exact commands, input hashes, seeds, environment.
- Results, negative cases, comparison quality, costs, limitations.
- What works, what does not, unresolved gaps.
- Implementation gate count / 12 and independent validation gate count / 12.
- One next question and its reason. Do not change upstream or publish a release as a substitute for evidence.
