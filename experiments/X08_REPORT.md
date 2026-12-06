# X08 report: strict six-opcode RTL of ASM-002

Date: 2026-12-06. Protocol: [X08_PROTOCOL.md](X08_PROTOCOL.md). CI run 47705513513 (ubuntu-26.04, oss-cad-suite 2026-12-06,
tarball sha256 in [results/X08_toolchain.sha256](results/X08_toolchain.sha256)). Local WSL run gave identical numbers.

## Deviation
RTL and the first testbench were written before the protocol (AGENTS.md asks for protocol first). Acceptance criteria were
fixed before any CI run. Formal depth was stated as bounded in the protocol; the proof in fact closed by k-induction (see below).

## Results (measured)
| Check | Result |
|---|---|
| Inherited campaign (seed 20261206, 20,000 programs) | 300,874 comparisons, 0 divergences (same count as the C-vs-assembly campaign) |
| Extended campaign (200,000 programs, injected states, invalid opcodes) | 881,881 comparisons, 0 divergences |
| Terminal idempotence | checked after every terminal state, 0 failures |
| Terminal / error coverage | halted 85,495; exhausted 15,670; failed 118,835 (budget 24,000, OOM 2,043, null 48,541, bad entity 38,438, bad opcode 5,813) |
| RTL mutants | 8/8 detected (46 to 8,487 divergences each) |
| Formal, SymbiYosys + boolector | all asserts proved: base case depth 6 and k-induction (k=5), 94 s; 7/7 cover goals reached (depth 40) |
| Formal mutants | R0-writable and budget off-by-one copies both fail the proof (local run) |
| Yosys generic synth | 5,661 cells, 1,451 flip-flops (1,344 + 107), 1,862 MUX; structure count only |

## Limits
- Formal properties hold under the assumptions in `rel_core.v` (decoder-valid operands, program length stable, attempts below 2^62), so they are conditional on the environment contract.
- `error != BAD_ENTITY` is proved for states reachable from reset; BAD_ENTITY is covered only by differential tests with injected states.
- Decoding stays in C; the core takes a fetched instruction. No timing, area, power, frequency or performance claim; generic cell counts are not a technology result.
- Agreement is on 1.18M compared steps plus bounded/inductive proofs of listed properties, not a full equivalence proof against the C reference.
- The formal mutant check was run locally only (not in CI).

## Verdict
X08 accepted: implementation and validation criteria A-D pass. Core roadmap 9/12 (75.0%). Next: X09 hybrid engine, after decision D3.
