# NOVA-X PCA — Parametric Computer Architecture

**Compute only what matters, where it matters, with the hardware that matters.**

Status: author-approved research direction, conceptual only. 2026-12-06. No hardware implemented, operating system booted, speedup measured, or novelty established. Separate research track; X00–X05 remain accepted (6/12); X06 remains the next primary gate. The original REL-ASM semantics and upstream NOVA/MATTER are untouched. Update 2026-12-06: [Architect 0.1](architect/README.md) implements P00 manifest validation and the P01 analytical memory sweep; both passed their preregistered acceptance as counting-model results, not measurements.

## Research question
Can jointly selecting the representation, execution strategy, placement and configuration of a bounded heterogeneous machine lower total cost at a declared observable, accuracy, resource and isolation contract compared with conventional and reconfigurable architectures using the same algorithms?

The target is a design space of computers, not a single universal chip. A design-time generator and a bounded runtime controller are distinct. Fixed silicon cannot arbitrarily transform SRAM into arithmetic gates, change physical wiring or manufacture extra lanes. Runtime grouping, scheduling, mapping, DVFS, power gating and explicitly provisioned reconfigurable fabric are feasible mechanisms to investigate.

```mermaid
flowchart TD
    Q[Observable / workload / contract] --> R[RESOLVE]
    H[Capability manifest and telemetry] --> R
    R --> P[Representation and placement plan]
    P --> O[REL-OS runtime / conventional host]
    O --> F[REL-FABRIC]
    F --> C[Scalar / vector / relational tiles]
    F --> M[REL-MEM active and passive banks]
    F --> I[Storage / network / I/O endpoints]
    C --> V[Guards and measurements]
    M --> V
    I --> V
    V --> R
```

## Documents
- [Architecture and parameter space](ARCHITECTURE.md)
- [Active memory and local microcode](ACTIVE_MEMORY.md)
- [System software, compatibility and isolation](SYSTEM.md)
- [RESOLVE, cost and Pareto selection](OPTIMIZATION.md)
- [Experiment plan and acceptance](PLAN.md)
- [Illustrative machine manifest](profiles/example.json) (not a simulator)
- [Architect 0.1](architect/README.md): P00 manifest validator and P01 analytical memory sweep ([protocol](architect/P00_P01_PROTOCOL.md), [report](architect/P00_P01_REPORT.md))
- [Evidence and prior art](SOURCES.md)
- [Research register](REGISTRY.md)
- [Decision](decisions/D-0001.md) — additive research track, no change to main hypothesis or roadmap denominator.
- [Decision](decisions/D-0002.md) — Architect 0.1 scope: P00 validation and P01 analytical sweep only.

Records follow the six-kind Markdown/frontmatter conventions of [clickbytes/research-boilerplate](https://github.com/clickbytes/research-boilerplate/tree/46b32b1e66b7038e2e21b73ff17499fa5d5053d6), scoped to this directory. IDs are local to PCA (cite as PCA:C-0001 etc.), never upstream NOVA IDs. The ledger is append-only; 0.0.0 is a draft record metadata marker, not a released version. Full boilerplate validator, generated manuscript, version/release automation and repository-wide migration are not installed; no claim of full framework compliance. No release without explicit author request. All entries are proposals, not retroactively preregistered experimental findings.
