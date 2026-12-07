# PCA P02 report: bounded microcode and event reference

Date: 2026-12-07. Protocol with predictions and two pre-run amendments: [P02_PROTOCOL.md](P02_PROTOCOL.md). Records: PCA:I-0002, PCA:D-0003, PCA:T-0003, PCA:Q-0002. Raw: [results/P02_summary.json](results/P02_summary.json), reproduced by `python -m architect p02 --check`.

## What was built
`simulator/microcode.py`: reference executor of profile `pca-microcode-0.1` (8 micro-ops, ownership by domain, per-block step budgets, staged writes with atomic commit, bounded FIFO queue of 8, cycle limit, host cancel). `tests/oracle_p02.py`: independent oracle using copy-and-swap on immutable snapshots. WAIT and WAKE were not implemented (deferred to P03).

## Results
| Check | Result |
|---|---|
| Hand scenarios (31 checks, H1-H12) | all pass in reference and oracle |
| Differential campaign | 3,000 random machines, 32,040 single-step executions, 34,599 full-state comparisons, 0 divergences |
| Determinism | 1,000 machines run twice, 0 differences |
| Mutants | 8/8 detected (hand scenarios and/or campaign) |
| Outcomes in campaign | commit 7,857; drop 12,758; aborts 8,451 (listed below); empty-queue stops 2,974 |

Abort outcomes: E-BUDGET 1,996; E-LINK 2,928; E-RANGE 1,957; E-PERM 1,280; E-NO-END 283; E-OVERFLOW 7. Abort share of processed events 29.1%.

Predictions: P1 held; P2 held (after fixing one scenario, see below); P3 held; P4 held (29.1%, inside 20-70%).

## Findings that matter
- The first run of the hand scenarios failed identically in both executors for H4: my scenario used the default step budget 8 for a ten-operation program, so both correctly returned E-BUDGET instead of the expected E-OVERFLOW. The error was in the hand expectation; the scenario now gives that block a budget of 16. This is the useful kind of failure: the two executors agreed and the hand check exposed the author's mistake.
- Campaign weaknesses, disclosed: mutants M5 (addition without wrap) and M7 (LINK_READ sees staged writes) produce 0 divergences in the campaign and were caught only by hand scenarios; E-OVERFLOW occurred in only 7 steps; 12,758 of 32,040 steps (40%) are drops on blocks already in ERROR, because random programs fail early and errors are sticky. The campaign is therefore weak on deep multi-event behaviour.
- Check order and load-error precedence had to be fixed during implementation (Amendments 1 and 2); the protocol was incomplete about unprogrammed blocks, which shows how easily such profiles hide gaps.

## Limits
Two executors by one author agreeing on finite cases shows consistency, not that the semantics are a good design. No timing, concurrency, WAIT/WAKE, program replacement or memory-technology content. Counters are semantic, not costs. PCA:T-0003 stays open for WAIT/WAKE and a timing-bearing model in P03.

## Next question
P03: a discrete-event trace/cycle model for banks, queue and fabric, to charge per-activation costs and answer PCA:Q-0006 (selection regret under charged costs), plus a campaign biased toward deep chains and queue pressure.
