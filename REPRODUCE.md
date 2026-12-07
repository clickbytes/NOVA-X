# Reproducing the NOVA-X results

All commands run from the repository root unless stated. Python is called `python3` on Linux and `python` on Windows. CI (`.github/workflows/reference.yml`) runs everything below on `ubuntu-26.04` with Python 3.14.7.

## Pinned tools
| Tool | Pin |
|---|---|
| Runner | GitHub `ubuntu-26.04`; `actions/setup-python@v5` Python 3.14.7 |
| C compiler | the runner's default `cc`/`gcc` (version printed in the CI log), `-O2` |
| oss-cad-suite | release 2026-12-06 (`oss-cad-suite-linux-x64-20261206.tgz`, tarball sha256 in `experiments/results/X08_toolchain.sha256`): Verilator 5.055, Yosys, SymbiYosys, boolector, z3 |
| PicoRV32 | YosysHQ commit `ef203c2b0a3fb793280f5114941416c425c5b461`, `rtl/third_party/picorv32.v` sha256 `0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622` |
| sky130hd liberty | OpenROAD-flow-scripts commit `e11f4f16fdaebaffdf01d8214e57a2c7043f4f8b`, `sky130_fd_sc_hd__tt_025C_1v80.lib` sha256 `ec0e1067a35c8bf20b11e58d1e8ac53326067e4dac84a125cc1b917a3518d0d9` |

## Commands per gate
| Gate | Command | Expected |
|---|---|---|
| X01 | `make -C native check` | 20,000 programs, 300,874 comparisons, 0 divergences |
| X02 | `python3 experiments/x02_quotient.py` | exhaustive checks pass; raw JSON equals `experiments/results/X02.json` except timings |
| X03-X05 | `python3 experiments/x03_mechanics.py`, `x04_urf.py`, `x05_delta.py` | counts as in the reports |
| X05b | `python3 experiments/x05b_bitset.py` | 14,016 correctness cases, predictions P1-P3 true |
| X06, X07 | `python3 experiments/x06_refine.py`, `x07_resolve.py` | acceptance blocks pass; timing fields vary by machine |
| X02-opt | `python3 experiments/x02_opt.py` | 1,137,990 trace comparisons, 0 mismatches |
| X08 | `make -C rtl diff`, `bash rtl/mutation_check.sh`, `cd rtl && sby -f rel_core.sby prove` and `cover`, `make -C rtl synth` | 1,182,755 comparisons, 0 divergences; 8/8 mutants; proofs pass |
| X09 | `make -C rtl x09`, `bash rtl/mutation_x09.sh`, `make -C rtl x09-synth`, `python3 experiments/x09_trace.py` | 0 wrong results in 500 matrices; 6/6 mutants; cycle totals 187,028 / 1,561,366 / 2,380,770 |
| X10 | `gcc -O2 -o x10_baseline experiments/x10_baseline.c && python3 experiments/x10_suite.py ./x10_baseline`, `bash experiments/x10_mutants.sh`, `./rtl/build/x09/tb_x09 --harvard` | 205 cases pass; 5/5 mutants; Harvard-style totals 187,028 / 1,264,556 / 2,116,619 |
| X11 | `cd rtl && bash x11_flow.sh <liberty> build/x11` then `python3 experiments/x11_estimate.py <liberty> rtl/build/x11 experiments/results/X09_bench.json experiments/results/X10_harvard.json` | areas and delays as in `experiments/results/X11_estimate.json` |
| PCA | `cd research/pca && python3 -m architect test`, `sweep --check`, `p02 --check` | committed results match byte for byte |

Timings (wall clock) differ between machines; deterministic counts, cycle totals, cell counts and committed PCA results must match exactly.

## Cross-platform observations (not independent replication)
Local Windows (Python 3.14, WSL Ubuntu 24.04 for RTL) and the Linux CI gave identical deterministic counts for X08 (1,182,755 comparisons), X09 cycle totals, X10 pass/fail and mutant detection, X11 areas and delays, and byte-identical PCA P01/P02 results. Wall-clock ratios differed (X07 worst heat regret 2.28 locally versus 1.36 in CI; X02-opt P1 ratio clause flipped), so timing conclusions below about 10% should be read as noise. Both environments were run by the same operator.

## Second-platform runs in CI (not independent replication)
Workflow `.github/workflows/cross-platform.yml` runs, on `windows-latest` and `macos-latest` with Python 3.14.7, the PCA unit tests and the byte-for-byte `--check` of P01-P04 results, plus the X02-H, X05b, X06-RB and X02 acceptance blocks (timing fields not compared). Both runners passed on 2026-12-07 (PR #25). The RTL and native-C parts are not covered on these platforms. The operator is the same, so this shows platform portability of the deterministic results, not independent replication.

## Independent replication
No independent replication exists. A request to an external party was not sent; the author can use this file and the raw JSON in `experiments/results/` and the `nova-x-evidence` and `nova-x-rtl-evidence` CI artifacts.
