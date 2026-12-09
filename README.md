# NOVA-X

**Compute only what matters.**

NOVA-X is the independent experimental continuation of [NOVA](https://github.com/clickbytes/NOVA), investigating observable-directed relational computation and architectures that can reduce the amount of work required for a specified result.

> Can the same bounded execution contract discover, select, verify and maintain cheaper representations of problems across different computational domains?

The objective is not another universal instruction set, nor a claim of a new physical theory. The proposed differentiator is a measurable, sound mechanism for goal-conditioned computation, adaptive representation, incremental updates and hardware execution. Existing techniques provide strong baselines; novelty is unestablished.

## Project boundaries

| Project | Responsibility |
|---|---|
| [NOVA](https://github.com/clickbytes/NOVA) | Stable relational semantics, REL-CORE, REL-ASM, VM |
| [MATTER](https://github.com/clickbytes/MATTER) | Contextual physical representations using its pinned NOVA dependency |
| NOVA-X | Experimental REL-O, URF, RESOLVE, reduction verification and native hardware |

NOVA-X imports a **selected source snapshot**, not the complete Git history or native GitHub fork relationship. Upstream is pinned at [bed7ee6](https://github.com/clickbytes/NOVA/commit/bed7ee6df1459fb5a3d44b2b2df9f9f7f90d44a8), branch research/rel-processor. NOVA and MATTER are not changed. See [UPSTREAM.md](UPSTREAM.md).

## Research architecture

```mermaid
flowchart TD
    A["Model + observable + horizon + error contract"] --> B["RESOLVE: choose a verified representation"]
    B --> C["URF: typed execution descriptor"]
    C --> D["REL-DELTA / QUOTIENT / REFINE"]
    D --> E["CPU reference / REL-RTL / hybrid engine"]
    E --> F["Result + correctness evidence + cost"]
    F --> G["Monitor assumptions and invalidate"]
    G --> B
```

RESOLVE must select from explicit bounded alternatives; it is not an oracle. If none meets the contract, run the full reference method or report unsupported. Account for all discovery, checking, conversion, monitoring and recovery costs.

## Research and evidence

- [Hypothesis and falsifiers](HYPOTHESIS.md)
- [Research plan and fixed progress gates](ROADMAP.md)
- [Experimental evolution and hardware alternatives](research/rel-processor/README.md)
- [Universal Relational Format](research/rel-processor/URF.md)
- [Observable-directed execution](research/rel-processor/OBSERVABLE_EXECUTION.md)
- [Analytical cost model](research/rel-processor/cost_model.py)
- [ASM-002 reference semantics](docs/REL_VM_ASM002.md)
- [Historical upstream benchmark report](analysis/ASM002_REPORT.md)
- [Agent operating instructions](AGENTS.md)
- [Status and unresolved questions](STATUS.md)
- [PCA: parametric computer architecture and active memory (conceptual research track)](research/pca/README.md)
- [PCA Architect 0.1: machine manifest validator and analytical memory sweep](research/pca/architect/README.md)

<!-- related:start · generated from the relations registry of clickbytes/clickbytes; do not edit -->
## Related projects

Projects of the same lab that this one continues, uses or is used by. The list is generated from [`relations.toml`](https://github.com/clickbytes/clickbytes/blob/main/relations.toml); the terms are in the [glossary](https://github.com/clickbytes/clickbytes/blob/main/GLOSSARY.md).

| Project | Relation | What it means here |
|---|---|---|
| [MATTER](https://github.com/clickbytes/MATTER) | sibling of | A division of responsibility: MATTER holds contextual physical representations, NOVA-X the cheaper execution. |
| [REL (NOVA)](https://github.com/clickbytes/NOVA) | continues | The independent experimental continuation of NOVA; NOVA keeps the stable semantics. |

<!-- related:end -->

## Reproduce the inherited baseline

On Linux x86-64 or WSL2, with a C17 compiler and make:

```sh
make -C native check
make -C native sanitize
python3 research/rel-processor/cost_model.py --test   # on Windows use `python`; full command list and pins: REPRODUCE.md
python3 research/rel-processor/cost_model.py
```

The upstream report records 20,000 generated programs and 300,874 state comparisons without divergence between C and Assembly. These bounded results were reproduced in NOVA-X CI using the inherited suite; this is not an independently designed replication. The cost model is analytical, not measured hardware performance.

## Current status

X00–X11 accepted: 12/12 roadmap gates (100%). Finite REL-QUOTIENT correctness passed, but timing was negative ([X02](experiments/X02_REPORT.md)). Exact discrete center-of-mass reduction passed ([X03](experiments/X03_REPORT.md)). A bounded typed URF0 interpreter passed four independent kernel families ([X04](experiments/X04_REPORT.md)). REL-DELTA passed bounded dynamic graph and event tests ([X05](experiments/X05_REPORT.md)); timing is workload-dependent and does not establish superiority over strong incremental algorithms. REL-REFINE passed on a linear stencil: a certified support truncation was never violated and used 0.33x the exact-cone work, but a cached Green kernel beats it on repeated queries and online recovery can cost more than the exact cone ([X06](experiments/X06_REPORT.md)). RESOLVE passed with a calibrated selector that beats fixed policies on the heat catalog (held-out regret 1.05) but not on the graph catalog ([X07](experiments/X07_REPORT.md)). Strict RTL of the six-opcode machine matches the C reference on 1.18M compared steps and satisfies formal properties ([X08](experiments/X08_REPORT.md)); it is synthesizable RTL only, with no fabricated hardware and no timing or area result. A fixed-function gather-reduce engine is bit-exact against an oracle and uses 8.35x fewer cycles than a matched-bus PicoRV32 on a sparse multiply-accumulate loop; most of that gain is removed instruction fetch ([X09](experiments/X09_REPORT.md)). A frozen pilot suite of 24 categories ran 6 expressible ones: soundness held, but coverage (6/24), parity (0/24) and specialisation (0 categories) missed their targets for the Python reference interpreter ([X10](experiments/X10_REPORT.md)). An open-PDK (sky130hd) synthesis-level estimate maps the engine to about a quarter of the area of PicoRV32 fast, with no place-and-route, signoff timing or measured energy ([X11](experiments/X11_REPORT.md)). All twelve gates are reached on their documented criteria; most architecture-level hypotheses (H2-H4) were not met. No new physical or hardware performance claims.

Public domain (CC0 1.0), see [Licence](#licence) below; the inherited PicoRV32 notice is preserved in [`rtl/third_party/`](rtl/third_party/). No release tag is implied by this bootstrap.

## Licence

Public domain. Everything written for this project (text, data and code) is dedicated to the public domain under [CC0 1.0](LICENSE): no rights are claimed, and anyone may copy, change and use it for any purpose without asking. Third-party material keeps its own licence; it is listed in [`CREDITS.md`](CREDITS.md) and marked file by file in [`REUSE.toml`](REUSE.toml).

If you think I deserve a contribution, please put my name somewhere in credits list. That should warm my heart <3
