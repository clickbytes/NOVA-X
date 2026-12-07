# Candidate hypothesis — observable-directed relational execution

Status: proposed, not validated. Core idea: optimize the work necessary for a specified observation rather than only the execution of a fixed instruction sequence.

For a declared admissible state space S, transition T, allowed input/intervention A, observable Q, horizon H, tolerance epsilon, invariants I and metric M, select a bounded representation R and reduced evolution U from a verified catalog. Exact persistent reduction is sufficient if Q=q∘R and R∘T_a=U_a∘R for all admitted states and inputs. Approximate reductions require explicit full-horizon error contracts, numerical assumptions and monitoring. No arbitrary-program optimizer is assumed.

## Separable hypotheses

- X-H1 soundness: every accepted exact reduction in the finite preregistered pilot matches the independent oracle; approximate reductions satisfy the declared bound and invariants. Invalid assumptions trigger rejection or defined recovery.
- X-H2 cross-domain coverage: one fixed execution contract supports all required cases in at least 20 of 24 frozen categories, without hidden host computation or domain-specific changes to core semantics.
- X-H3 parity: at least 20/24 categories achieve end-to-end time at most 1.25x a strong matched baseline. This is an ambitious target, not a forecast.
- X-H4 specialization: at least three frozen categories achieve >=2x end-to-end speedup or <=0.5x energy to solution at matched quality and resources. Measure energy only with appropriate calibrated or physical evidence.
- X-H5 architecture: a common hardware execution mechanism improves cost over conventional hardware implementing the same reductions, not merely over naive full-state simulation.

Report semantic coverage, performance, memory, energy and fallback independently. Define exact case counts, baseline, tolerances, resource class, inputs and seeds before any measurement. Compare against partition refinement, incremental computation, model order reduction, sparse/structured compilation and adaptive methods. A successful combination is not proof of novelty.

## Falsification

A wrong accepted result refutes the bounded soundness claim. Failure to reach any target refutes that specific pilot target, not all other hypotheses. Costs include preprocessing, search, proof, representation conversion, monitoring, recovery, transfers and output. If strong baselines already implement the same reduction more efficiently, the architectural advantage is not established. No claim of solving quantum exponential scaling, P vs NP, or discovering new laws of physics.

## Candidate variants

REL-DELTA: dependency-driven change propagation.
REL-QUOTIENT: exact observable equivalence / sufficient state.
REL-REFINE: error-controlled adaptive representation.
URF: typed logical execution descriptors spanning dense, sparse, implicit and dynamic domains.
RESOLVE: cost-aware selection among verified candidates.
REL-RTL: strict structural reference, then an experimental hybrid only after useful workloads are identified.

## Status after gates X00-X11 (2026-12-07, appended; the text above is unchanged)

H1 holds for the finite pilot; H2 is not met (6/24); H3 is not met for the Python reference interpreter; H4 is not met and energy is untested; H5 is supported only against a small non-pipelined core on one loop shape. Evidence levels and negative results: [experiments/PROGRAMME_REPORT.md](experiments/PROGRAMME_REPORT.md). Hypothesis text and the 12-gate denominator are unchanged; no new claim of novelty or priority.
