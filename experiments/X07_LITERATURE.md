# Literature note for X06 and X07 (2026-12-06)

Reading level for every entry: **search-result abstract or page extract only**, not full text. This is a screening note, not a novelty audit; no priority or novelty claim follows from it. Full-text reading and CGRA, PIM and autotuning comparators remain open (PCA:T-0004).

| Mechanism in NOVA-X | Prior art seen | What it means for the claim |
|---|---|---|
| X02 REL-QUOTIENT (observable partition) | Paige and Tarjan, *Three Partition Refinement Algorithms*, SIAM J. Comput. 16(6):973-989, 1987, DOI 10.1137/0216062: the standard efficient relational coarsest partition / maximum bisimulation algorithm | X02's backward refinement is a re-implementation of a known technique; a fair performance baseline is Paige-Tarjan, not the direct interpreter alone |
| X05 REL-DELTA (dynamic reachability) | Demetrescu and Italiano, *Fully dynamic transitive closure: breaking through the O(n^2) barrier*, FOCS 2000 (J. ACM 52(2):147-156, 2005): O(n^2) amortized updates with unit-time queries on general digraphs, subquadratic on DAGs | X05's affected-source baseline is not state of the art; a stronger baseline is the open follow-up X05b |
| X05 / X07 incremental computation | Budiu, McSherry, Ryzhyk and Tannen, *DBSP: Automatic Incremental View Maintenance for Rich Query Languages*, PVLDB 16, 2023 (arXiv 2203.16684): incrementalises programs from integration/differentiation operators, work proportional to the change for linear operators | Change propagation as a general mechanism is established |
| X06 REL-REFINE (error-controlled truncation) | Munsky and Khammash, finite state projection, J. Chem. Phys. 124:044104, 2006: truncate the state space with a certified bound from retained mass; later adaptive and time-stepping variants (e.g. arXiv 1707.08236, 2504.03070) | X06's support truncation with a tail certificate is the same family; the novelty candidate is only the observable-directed, online-event, replay-with-charged-cost contract, if it survives audit |
| X06 goal-oriented error control | Becker and Rannacher, *An optimal control approach to a posteriori error estimation in finite element methods*, Acta Numerica 10:1-102, 2001, DOI 10.1017/S0962492901000010: dual-weighted residual, error in a target quantity via an adjoint problem | X06's observable-directed region is a dual-weight idea with a closed-form a-priori weight instead of a solved adjoint |
| X07 RESOLVE (selection) | Rice, *The Algorithm Selection Problem*, Advances in Computers 15:65-118, 1976, DOI 10.1016/S0065-2458(08)60520-3: selection mapping from problem features to algorithms, performance criterion; later survey Kotthoff, arXiv 1210.7959 | RESOLVE is an algorithm-selection instance; the baselines for X07 must be standard selectors (fixed best-on-training, feature-based classifier, per-instance oracle) |

## Consequences adopted for X07 (frozen in the X07 protocol)

1. Report selection regret against three references: always-exact, best-fixed-on-training, and the per-instance oracle (Rice's performance criterion).
2. Charge feature extraction and selection cost, as Rice's framework leaves implicit.
3. Do not describe any X02-X07 mechanism as new; state which established technique it re-implements.
