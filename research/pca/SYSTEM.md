# REL-OS and system compatibility

Status: options, not an implemented OS or claim of faster Windows. A conventional CPU plus accelerator is the lowest-risk boot path. Native general-purpose REL hardware would require a separately defined architectural contract and software toolchain. Running Windows through x86-64/ARM64 emulation needs correct instruction/system semantics and sufficient performance; native Windows requires a supported platform and port outside project control. Linux port or a small custom OS is a later option. Six current REL opcodes alone do not provide a practical protected modern OS substrate.

## Staged candidates
1. Existing x86-64/ARM64 Linux host with simulator/library and explicit offload; no kernel changes.
2. Conventional host plus FPGA/simulated accelerator, driver/runtime, capability discovery and shared buffers or DMA.
3. Full-system simulator with a conventional boot core (e.g. RISC-V), device model, interrupts and memory protection; boot minimal Linux, test isolation.
4. Optional REL-native experimental kernel only after ISA, ABI and privilege contract exist. Windows compatibility is a separate feasibility question, not a deliverable of the current roadmap.

Required for credible system operation: boot ROM/firmware, timers, interrupts/exceptions, MMU or equivalent protection, virtual memory, atomics and memory ordering, coherent or explicit noncoherent DMA, IOMMU/capabilities, syscall/ABI/toolchain, drivers, resource accounting, preemption/cancellation, crash recovery and debug. Active microcode must have owner-bound address ranges, privilege checks, quotas, revocation and fault containment; prevent stale DMA writes after process exit or remapping. Verify cache visibility, versioned commit, ordering, deadlock and fairness; include adversarial tests. Boot and desktop benchmarks must compare same functionality, security, correctness and hardware resource class. No invented OS speedup targets treated as evidence.

Potential workloads: boot to specified service readiness, filesystem indexing, IPC, dependency-aware UI updates, memory allocation, networking, package rebuild, database scan, dense numeric/control workload, idle power. Measure latency distributions, throughput, memory, energy if calibrated, correctness and compatibility. Use application-level tests before full OS claims. Ordinary code with little parallelism or data reuse may be slower. Graphics requires actual graphics pipeline or suitable software implementation.
