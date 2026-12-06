# X10 protocol: frozen cross-domain pilot suite and H1-H5 reporting

Frozen before any X10 measurement or code (commit order: this file and `X10_MANIFEST.json` first). Hypothesis text: [HYPOTHESIS.md](../HYPOTHESIS.md).

## Question
How much of the 24-category cross-domain target is reachable with the existing mechanisms (URF0 interpreter from X04, engine from X09),
and how do the results compare with strong native baselines? Each of H1-H5 is reported on its own; no composite verdict.

## Frozen inputs
- 24 categories and their required operations and cases: `X10_MANIFEST.json` (draft queue from `research/rel-processor/URF.md`). The category count of 24 treats GEMM and FFT as one category with two required cases.
- Expressibility rule (mechanical, not judged per case): a category is expressible iff every required operation is in `urf0_ops`. Result fixed by the manifest: 6 of 24 (C01, C02, C03, C05, C14, C18). Categories outside the rule count as NOT covered, not as untested.
- Rule check (negative controls): for every one of the 18 non-expressible categories, the suite builds a descriptor that uses one of its missing operations (or a structure that URF0 cannot represent) and requires that URF0 rejects it explicitly with a ValueError. A category whose probe is accepted invalidates the rule.
- Seeds: 20261206 (splitmix64 in Python and C). Tolerances: exact for bool/u32; f64 relative 1e-9 plus absolute 1e-12 against the oracle.
- Oracles: independent straight-line Python (no urf0 import) for every case. The native baseline is also checked against the oracle.
- Baselines: native C (gcc -O2, same algorithm, CSR/dense/stencil loops, kernel time only, best of 5 repeats) built in CI. This favours the baseline; URF0 time includes descriptor construction and host loop control. A GPU, GraphBLAS or SIMD library baseline is not included and is listed as a gap.
- Hardware evidence for H5: the X09 engine versus PicoRV32 on a unified bus (inherited) and, new in X10, PicoRV32 with a zero-wait instruction port (Harvard-style) on the same 500 matrices, because X09 showed 79% of Pico bus transfers were instruction fetches. Sparse integer analogues of the six executable categories are the X09 families (random sparse, tridiagonal, dense, boolean graph step); the mapping is by loop shape and is not a category-specific measurement.

## Hypothesis evaluation rules
- H1 soundness: all executed cases of expressible categories match their oracle; all 18 rule-check probes rejected. Any wrong accepted result refutes H1 for this pilot.
- H2 coverage: categories where every required case passes in URF0, over 24. Target 20/24. Report the count; pass iff >= 20.
- H3 parity: categories whose URF0 end-to-end time on the largest scalable case is <= 1.25x the native baseline. Non-expressible categories count as failed. Target 20/24. Pass iff >= 20.
- H4 specialisation: categories with >= 2x end-to-end speedup (or <= 0.5x energy) over the native baseline at matched quality. Energy is not measured; reported as not tested. Pass iff >= 3 categories show >= 2x.
- H5 architecture: cycles of the X09 engine relative to PicoRV32 unified and Harvard-style on the loop shapes; reported as numbers with the lower-bound argument. H5 is supported only if the engine beats the Harvard-style configuration in total cycles, and even then only for the loop shape tested.
- Algorithmic speedups from X02, X05, X06 are cited separately and are not part of the suite verdicts.

## Falsifiers
H1: any mismatch with an oracle or any accepted probe. H2-H4: counts below target, which refute only the specific pilot target. H5: engine cycles >= Harvard-style Pico cycles.

## Gate acceptance (X10)
The suite is frozen and runs end to end in CI; all six expressible categories have small, scalable and held-out cases checked against oracles; negative controls and the native baseline run; H1-H5 are reported independently with their counts; limits stated. The gate passes on completeness of this reporting, not on reaching the targets.

## Known limits (frozen)
Pilot with one concrete representative per expressible category, 1D/sparse kernels, no GPU or library baselines, no energy measurement, no cache/NUMA control beyond best-of-5, GitHub-hosted runner timing noise. The 18 non-expressible categories are not implemented in any form.
