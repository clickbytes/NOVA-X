# X02 result — exact finite observable reduction

Protocol: [X02_PROTOCOL.md](X02_PROTOCOL.md), committed before implementation as 87005a8d1fd361eac9209a6fb8dca2e7ce31a77f. Executed commit f56a6f4a7ba90a7cb82c271e293da9c15b72ffdb. Evidence: [CI run 47662655056](https://github.com/clickbytes/NOVA-X/actions/runs/47662655056); [artifact](https://github.com/clickbytes/NOVA-X/actions/runs/47662655056/artifacts/15993545823). Exact raw result extracted from job log: [X02.json](results/X02.json). X02 acceptance: pass within the frozen finite domain, not a proof of universal correctness or novelty.

5898 machines, 23592 machine-horizon cases (raw field layers counts cases), 264390 trace checks, 210984 ordered state pair checks, 211512 layer transition checks; no assertion failed. Redundant 64-state ring reduced to 2 classes; unique-output control stayed 64; delayed-observation control was split at horizon 1; five invalid requests rejected.

Cost: median of five repeated batches of 4096 queries; original 1.289492 ms, quotient 2.844920 ms, setup 10.077127 ms. Quotient is ~2.21x slower before setup, no positive break-even. 8192 direct transition cells vs 32 reduced transition cells across 8 layers; 36864 mapping cells across 9 layers, excluding observations and Python object overhead. Smaller transition table is not smaller complete representation. Timing is descriptive, not a fair claim of optimal algorithms: candidate performs explicit validation and horizon management, direct interpreter assumes valid input. Future comparison must match input validation and exploit persistent equivalence / mapping lifetime. Do not edit protocol retrospectively. The performance hypothesis is not supported on this workload; correctness criterion passed.

Environment and X01 reproduction evidence:
```
Linux ip-10-0-141-57 7.0.0-1018-aws #19-Ubuntu SMP PREEMPT Tue Nov 10 20:30:58 UTC 2026 x86_64 GNU/Linux
cc (Ubuntu 15.2.0-16ubuntu1) 15.2.0
Python 3.14.4
9b26687e4cc6bd60e4eb72d60b1859536333dbad164cdbff3c61654a082e11a9  native/build/campaign-sanitized.json
9b26687e4cc6bd60e4eb72d60b1859536333dbad164cdbff3c61654a082e11a9  native/build/campaign.json
c8012280a947fc56e7f53e858847082d74c12f383eeeb6cf0383f630e908e1c6  native/build/trace-sanitized.json
c8012280a947fc56e7f53e858847082d74c12f383eeeb6cf0383f630e908e1c6  native/build/trace.json
```
Both native check and sanitize repeated 20000 programs / 300874 comparisons / zero divergence; cost model 4 tests passed. Original and sanitized output checksums match. X01 accepted for reproduced inherited suite, not independent design or external replication.

Next X03: exact rational mechanical reduction with positive/negative controls. Optimize quotient only in a distinct preregistered follow-up. No changes to ISA.
