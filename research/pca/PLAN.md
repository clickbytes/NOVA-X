# PCA independent research plan (draft, no results)

The original X00–X11 gates stay fixed; X06 and X07 are prerequisites for any claim of integrated verified selection. PCA phases below are a separate proposed sequence, not additional completed core gates. No release, fabrication or OS commitment.

| Phase | Deliverable and exit criterion |
|---|---|
| P00 | Architecture manifest and validation rules; reject impossible units/capabilities, invalid ranges, overcommit and unsupported dynamic requests. |
| P01 | Analytical active-memory sweep at equal payload and equal physical capacity; independent hand calculations, metadata/queue/engine area assumptions, Pareto fronts and sensitivity. No calibrated energy claim. |
| P02 | Executable bounded microcode/event reference; full state oracle; exact deterministic semantics, invalid permissions, queue overflow, race, cycle and cancellation controls. |
| P03 | Discrete-event trace/cycle model for banks, queues, compute, fabric and transfers; independent accounting, latency and bandwidth limits; static vs adaptive granularity. |
| P04 | Joint placement and algorithm selector on frozen training/held-out workloads; compare fixed choices, strong host algorithms, fixed PIM, adaptive policy; charge setup, monitoring and migration. |
| P05 | Minimal RTL microcode/queue/guard bank module; differential against reference, formal safety invariants, generic synthesis; calibrated PDK study separately. |
| P06 | System simulation/host integration, driver and isolation; Linux boot only if a conventional boot core and complete required platform exist; native OS later. |
| P07 | Cross-workload comparison, Pareto profiles, negative regimes and independent reproduction request; no full-computer claim without evidence. |

## First experiment proposal (freeze separately before measuring)
P01: sweep Gl=64,256,1024,4096,16384,65536,262144,1048576,67108864 bytes; m=8,32,128 bytes; payload 4,16,32,64 GiB; fixed physical budgets separately. Add candidate engine ratios, symbolic queue/area/energy terms only when calibrated. Use trace families: contiguous local events, uniform random updates, global invalidation, dense streaming and idle; at least one held-out locality pattern. First reproduce analytical 16 GiB/4 KiB/32 B result. Validate capacity conservation, monotonic metadata overhead, no active blocks at zero events, worst case all blocks active, no free migration. Do not infer cycles from counts without a model. Follow with event simulator only after cost/accounting definitions pass.

Suggested tools: Python standard library reference, C for matched host baseline, Verilator/Icarus/Yosys for RTL, gem5 or other explicitly selected full-system simulator, optional OpenROAD. No hardware purchase necessary initially. Freeze commands, seeds, input hashes, baseline resource budgets, independent oracle and tolerances in an iteration record before execution. Preserve raw outputs; report what works, fails, gaps, negative controls and next question. The scope of P01 is proposed; I-0001 is planned, not a claim of completed preregistration.
