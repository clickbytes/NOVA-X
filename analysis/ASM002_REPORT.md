# ASM-002 native execution report

Run date: 2026-12-06. This is a bounded empirical conformance result for the frozen backend in [the semantics document](../docs/REL_VM_ASM002.md), not a proof of universal equivalence, correctness of the shared specification, or computational universality.

## Campaign

The harness validated and ran 20,000 newly generated programs with SplitMix64 seed `20261206`. It recorded 300,874 canonical state comparisons, including one terminal idempotence check per program. The two implementations had **0 divergences**. No counterexample was produced.

| Coverage or outcome | Observed count |
| --- | ---: |
| `NEW` executions | 20,007 |
| `GET` executions | 29,636 |
| `SET` executions | 8,550 |
| `COPY` executions | 28,634 |
| `JEQ` executions | 184,093 |
| `HALT` executions | 8,396 |
| JEQ taken / not taken | 182,931 / 1,162 |
| Halted / exhausted / failed programs | 8,396 / 1,558 / 10,046 |
| Runtime errors: budget / OOM / null source / bad entity / bad opcode | 1,642 / 300 / 8,104 / 0 / 0 |

All six opcodes and both JEQ outcomes occurred. Each generated file passed the bytecode validator before execution. The generator and its fixed call order are in `native/harness.c`; the output JSON records the seed and observed counts.

The earlier probe's archive and seed are unavailable. Its reported 20,000 programs and 90,012 comparisons remain unverified; this campaign is a new run, not a reproduction.

## Independent workload checks

| Workload | Checked cases | Result against independent oracle |
| --- | ---: | --- |
| Unary increment and saturating decrement | 32 (both operations for values 0–15) | All final unary chain depths matched |
| `A+B` allocation-capacity pairs | 256 (`A,B` in 0–15) | 207 halted successfully; 49 returned explicit OOM under the frozen policy that starts with `A+B` input entities and allocates `B` result entities |
| Conditional branch | 2 | Taken and fall-through results matched |
| CM2 translation | 16 initial counter pairs | Both counters, source configurations, and halting matched the direct CM2 interpreter |
| Directed three-vertex reachability | 4,608 graph/query pairs | 3,456 reachable and 1,152 unreachable results matched independent BFS |

The test harness also checks invalid opcode, register, relation label, jump, and reserved operands; OOM; null `SET` source; invalid runtime entity; budget exhaustion; natural exhaustion; `HALT`; read-before-write `GET d,d,label`; deletion by `SET` to `R0`; immutable `R0`; and repeated terminal calls.

## Benchmark protocol and measurements

The benchmark used 5 fresh processes, 10 warmups and 100 measured runs per workload in each process (500 samples per workload). Toolchain: `cc (Debian 14.2.0-19) 14.2.0` with `-O2 -std=c17 -Wall -Wextra -Werror` on `x86_64`. Timings are milliseconds, shown as median (IQR), pooled across samples. These are descriptive measurements; no general speed advantage is inferred.

| Workload | Cases/run | Total ms | C execution ms | Assembly execution ms | Loading ms | Decode ms | Initialization ms | Verification ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| addition | 256 | 0.202 (0.010) | 0.010 (0.000) | 0.008 (0.000) | 0.024 (0.001) | 0.010 (0.000) | 0.008 (0.000) | 0.020 (0.000) |
| cm2 | 16 | 0.020 (0.001) | 0.001 (0.000) | 0.001 (0.000) | 0.002 (0.000) | 0.001 (0.000) | 0.001 (0.000) | 0.001 (0.000) |
| conditionals | 2 | 0.005 (0.000) | 0.000 (0.000) | 0.000 (0.000) | 0.000 (0.000) | 0.000 (0.000) | 0.000 (0.000) | 0.000 (0.000) |
| graph_reachability | 4608 | 17.295 (0.412) | 0.972 (0.069) | 0.962 (0.013) | 2.427 (0.118) | 1.654 (0.021) | 0.156 (0.004) | 0.363 (0.006) |
| unary | 32 | 0.026 (0.001) | 0.001 (0.000) | 0.001 (0.000) | 0.003 (0.000) | 0.001 (0.000) | 0.001 (0.000) | 0.002 (0.000) |

Source commit: 6037972d2c46d23c4bc4e10f4b6cfd7c781a5043; harness binary SHA-256: d6c398544bbbcccaa2970c49588b3c35660b18c7f32edf0992d6ecc6146094c0.

| Workload memory and counts per measurement | Bytecode file bytes (sum) | Native program bytes (sum) | State bytes (sum) | Entity slots used/free per case | Relation slots used/free per case | Searches | Allocations | Unreachable entities | State bytes per occupied entity/relation |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| addition | 39,936 | 38,912 | 167,936 | 21.52 / 10.48 | 0.00 / 128.00 | 0 | 1,668 | 5,268 | 44.32 / 0.00 |
| cm2 | 4,672 | 4,608 | 10,496 | 5.00 / 27.00 | 3.00 / 125.00 | 88 | 32 | 56 | 148.72 / 268.96 |
| conditionals | 200 | 192 | 1,312 | 2.50 / 29.50 | 0.00 / 128.00 | 0 | 1 | 1 | 273.33 / 0.00 |
| graph_reachability | 14,211,072 | 14,192,640 | 3,022,848 | 3.00 / 29.00 | 4.50 / 123.50 | 146,304 | 13,824 | 0 | 218.67 / 169.56 |
| unary | 2,176 | 2,048 | 20,992 | 8.00 / 24.00 | 7.03 / 120.97 | 32 | 16 | 15 | 141.76 / 148.61 |

Bytes per occupied entity and relation divide the fixed state size by each nonzero occupancy and average over nonempty cases. The relation array is fixed-size, so these are amortized state-footprint ratios, not dynamic allocation sizes.


The load stage reads bytecode and the prepared initial state from a temporary sequential workload file; filesystem cache may be warm. Construction includes workload construction and bytecode-image encoding. Initialization copies the same prepared initial state to each executor. Each engine's execution was timed separately. Verification times a final canonical state comparison; step-by-step comparisons are part of the conformance run, not charged to either engine's execution time.

The complete per-workload memory and cost distributions are in [`ASM002_PERFORMANCE.json`](ASM002_PERFORMANCE.json). They report portable bytecode-file bytes, decoded native program bytes, state bytes, occupied/free entity and relation slots, bytes per occupied entity and relation, searches, allocations, unreachable entities, and the five timing stages above.

## Assembly review and limits

The compiled `rel_step_asm` disassembly was reviewed. It preserves `RBX`, `R12`, and `R13` with balanced push/pop pairs, uses only caller-saved registers otherwise, makes no calls, and has no stack locals. Program operands are validated before execution; runtime entity values are range-checked before relation addressing. Relation indexing is bounded by the 32-entity and four-label limits. AddressSanitizer and UndefinedBehaviorSanitizer passed for the C translation units and harness; they do not instrument handwritten Assembly.

The result applies only to these finite inputs, this frozen machine, this build, and Linux x86-64. The x86-64 Linux CI job is added. There is no text assembler in this iteration; the assembler stage is partial. Go and C# instruction interpretation are deferred. Historical physics, arithmetic, logic, and graph prototypes remain separate and do not become this VM's instructions. No formal equivalence proof or claim of computational universality follows.

The C harness generates [`ASM002_TRACE.json`](ASM002_TRACE.json), which the [read-only HTML viewer](ASM002_TRACE_VIEWER.html) displays without executing REL.
