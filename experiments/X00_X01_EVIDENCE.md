# X00 / X01 initial baseline reproduction

NOVA-X commit fe2c33ea560af2427c648a4ea5ace118ad4849ce. GitHub Actions run https://github.com/clickbytes/NOVA-X/actions/runs/47662360603, job 146122546083, 2026-12-06. Fresh checkout of exact commit (Ubuntu 26.04.1 LTS, runner image 20261129.15.1, Git 2.56.1). Prior import verification matched all 17 Git blob IDs to the pinned NOVA source.

Observed logs: make -C native check and make -C native sanitize both passed. Each reports 32 unary, 256 addition pairs (207 success/49 explicit OOM), 16 CM2, 4608 graph queries (3456 reachable), and campaign 20000 programs with seed 20261206, 300874 comparisons, zero divergences. Python cost model: four tests passed. Sanitizers instrument C, not assembly. This is a new execution of the same upstream test suite, not an independently designed replication.

X00 accepted (source integrity, clean checkout and reference commands). X01 preliminary acceptance of functional reproduction; exact compiler version and generated output checksums were not recorded by this run, so gate remains open until the enhanced workflow records those. No performance conclusions.
