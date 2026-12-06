# X03 — exact mechanical observable reduction

Protocol: [X03_PROTOCOL.md](X03_PROTOCOL.md), committed before implementation as 15e121aa08536d869f712c9774fb5c82735c6643. Executed commit f23503189fb54af2a4ccea8afa2aa895fdfe0f38. Evidence: [CI run 47662974627](https://github.com/clickbytes/NOVA-X/actions/runs/47662974627), job 146124479815; [raw output](results/X03.json).

Acceptance: pass for the declared discrete rational model. 320 cases, 2000 exact aggregate-state comparisons, 52080 full-reference pair evaluations and 1680 aggregate steps. Zero assertion failures. The reduction eliminates pair evaluations after initial aggregation for the chosen observable. The spring model also admits an optimized O(n) force evaluation; pair counts are not evidence of speed superiority.

Negative controls: two distinct systems share the same initial aggregate yet have different internal energies (2/3 vs 8/3) and evolve to different centers under quadratic external acceleration (1/64 vs 1/16). Five invalid requests rejected. Reduction is valid only with appropriate declared assumptions; caller-declared field kind is not yet automatically inferred or independently verified.

Decision: X03 accepted within the frozen domain. No new physical law, no timing or hardware claim. The shared execution contract and proof/guard representation remain open. Next X04: typed URF interpreter and independently checked dense/sparse/affine kernels.
