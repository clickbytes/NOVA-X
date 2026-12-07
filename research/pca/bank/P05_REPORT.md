# PCA P05 report: single-block microcode executor in RTL

Date: 2026-12-07. Protocol (frozen before RTL): [P05_PROTOCOL.md](P05_PROTOCOL.md). Records: PCA:I-0005, PCA:D-0006. Raw: [results/](results/). Flow: `bash bank/run_p05.sh` (needs Verilator, Yosys, Python), pinned oss-cad-suite 2026-12-06 as in X08.

## Results
- **P1 held.** 20,006 vectors (6 hand cases + 20,000 seeded random) and 0 mismatches against the P02 reference on outcome, step count, version flag and all eight words.
- **P2 failed.** Outcome mix: COMMIT 5,588 (28%), E-BUDGET 6,044 (30%), E-RANGE 8,216 (41%), E-NO-END 158 (0.8%). All four outcomes occur, but E-NO-END is below the 5% I predicted, so that path is exercised by only 158 vectors (plus one hand case). The campaign is also heavy on aborts (72%), so successful long computations are comparatively rare.
- **P3 held.** 8/8 RTL mutants detected within 3,000 vectors each.
- **P4 failed.** Generic synthesis gives 3,386 cells and 1,143 flip-flops, above the 300-700 I predicted: the unit registers copies of program (256 bits), original words (256), work (256) and output words (256) as well as the registers. This is a straightforward, unoptimized microarchitecture, not a design recommendation; the cell count is a generic Yosys count, not an area.

## Limits
Subset only (no LINK_READ, REDUCE, NOTIFY, queue, ownership or fabric); no multi-block system; no memory array, timing, power or technology mapping; no formal proof; the oracle is the P02 reference written by the same author, although P02 itself was cross-checked by an independent oracle. The first run had zero mismatches, so the differential test found no RTL bugs; its value rests on the mutants, which all differed. Single author, no replication.

## Next
P06 would need link, reduce and notify in RTL plus a fabric model, which depends on a memory-technology decision that the author has not made.
