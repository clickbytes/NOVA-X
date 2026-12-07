# X06-RB report: X06 REFINE versus a certified spectral reduced basis

Date: 2026-12-07. Protocol (frozen before code): [X06_RB_PROTOCOL.md](X06_RB_PROTOCOL.md). Code `experiments/x06_rb.py` (imports `x06_refine.py` unchanged), raw `experiments/results/X06_RB.json`. Side path; no core gate change. Counts are arithmetic operations, not time, so the result is deterministic.

## Results (96 cases: lambda 1/4 and 1/6, four initial-data kinds, four event kinds, eps 1e-3, 1e-6, 1e-9; n = 2048, window of 8 cells, H = 64)
- **P1 held:** REFINE needed 73x to 274x fewer multiply-adds than the certified reduced basis (median 120x) in every case; no case was infeasible for REFINE.
- **P2 held:** the reduced-basis certified bound was never violated by the true error. **P3 held:** the REFINE bound was never violated (largest true error 5.1e-10 at eps 1e-9). **P5 held:** the full basis matches B1 (largest difference 1.0e-13). The hand check passes.
- **P4 held:** the certified mode count is 1.56x the smallest mode count that meets the tolerance by true error (median); the certified count is a median 802 of 2,048 modes (386, 560, 689 for a smooth initial state at eps 1e-3, 1e-6, 1e-9).

## What it means and what it does not
The reduced basis is a global spectral method, so projecting the initial state and the event impulses onto K modes costs n*K, while the observable is a window of 8 cells and depends only on a cone of at most 129 cells; local support wins by a large factor for this local goal functional. The result is expected from the structure; it is not a statement about reduced-basis methods in general, where the observable and the solution are global or parameters repeat (repeated queries amortise the basis and the dual state).
Two things weaken the headline. (1) At H = 64 and these tolerances REFINE costs 0.78-1.28x of the exact cone B1 (median 0.95x), so almost all of the gain over RB comes from locality of the cone itself, not from certified truncation; X06's own larger savings appear at larger H. (2) The strongest simple comparator, the adjoint or dual-state approach that goal-oriented methods are built on, equals X06's B2 cached Green function for this problem and was not re-run here.

## Limits
Homogeneous family only (the analytic spectral basis exists only there), lambda <= 1/4, analytic basis (a POD or greedy basis and DWR adaptive mesh refinement were not implemented), arithmetic counts instead of time, one operator and one window size. Literature basis was excerpt-level only. Single author, no replication, no novelty claim.
