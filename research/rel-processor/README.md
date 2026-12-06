# NOVA relational processor — research track

Status: proposed research, not a released version, benchmark or proven architecture. Base: main 5e6eeb9bd3b2f26028be299f1eb59fb1355a8975 (ASM-002). Keep this branch independent; no merge to main, no release tag. Outstanding main questions Q-0009, Q-0010, Q-0012 and T-0002 remain unresolved and unchanged. Reserve central identifiers on the future version branch before integrating; this document uses local experiment IDs only. Do not edit generated records. Repository gates have not been run via the connector.

## Research question and falsification

Can an architecture with native relation traversal, locality-aware state and parallel interaction scheduling reduce end-to-end time or energy at matched accuracy versus optimized conventional hardware? Minimal instruction count is not evidence of lower complexity, speed, or a new theory of physics. Compare strict REL, optimized semantically equivalent lowering, and a hybrid relational/numeric accelerator; do not silently add opcodes to the frozen six-instruction experiment. A negative result is a valid outcome. Reject a candidate if correctness fails, if gains disappear when transfers and preprocessing are counted, or if it is dominated by matched baselines over the declared workloads. Novelty unknown; prior-art screening required.

## Architecture alternatives

| Candidate | Description | Likely bottleneck |
|---|---|---|
| A strict scalar REL | NEW GET SET COPY JEQ HALT, exact ASM-002 behavior | numeric encoding, serial dependencies |
| B compact REL | same semantic operations, compact bytecode, pipelined decoder, banked SRAM | branching, memory conflicts |
| C relational accelerator | batched traversal, edge streaming, frontier scheduling, gather/scatter; explicit extension | dynamic topology and synchronization |
| D hybrid REL + numeric | C plus FP32/FP64/vector or fixed-point pipeline, conventional host, DMA | memory bandwidth, precision, communication |
| E distributed tile | local entity banks, message queues, deterministic reductions, halo exchange | partition cuts, load imbalance, network |
| F near-memory | execute traversal/reduction near state; study only after D | memory technology, verification, manufacturing |

Keep A as semantic oracle; B must prove equivalence before using compact encoding. C–F are separately named experimental extensions, not evidence for the original six-opcode hypothesis. Explore edge-centric vs entity-centric layouts, dense fixed label slots vs CSR vs mutable adjacency, structure-of-arrays vs array-of-structures, explicit vs implicit lattice neighbors, caching vs scratchpad, synchronous double buffering vs event scheduling, deterministic reduction vs fast reduction. No assumption that explicit graph representation is cheaper than an implicit grid.

## Hardware complexity

ASM-002 has 16 x 32-bit registers, 32 entity identities plus null, four single-valued labels per entity, 128 relation cells, no deletion/reuse of entities. The canonical register + relation payload is 576 bytes (excluding program, counters, control and alignment); 6-bit identity encoding could reduce that payload to 108 bytes if semantics and invalid-state handling are preserved. Three opcode bits suffice for six operations; four register bits and two label bits suffice for legal operands, but branch target width depends on program length. Existing records are 128 bits/instruction; 32-bit candidate encoding is plausible for bounded PC, not an adopted format. First RTL uses original format and explicit status/error/counter semantics including read-before-write, immutable R0, exhaustion-before-budget and terminal idempotence.

Core blocks: decoder, PC/control FSM, register file, relation SRAM, allocator, status counters, bounds checking, debug trace. A scalar core is relatively tractable; multi-bank parallel read/write requires arbitration, stalls, atomic updates, hazard handling. Scaling adds free-list/generation IDs, coherence, partitioning, backpressure, DMA, ECC, reset/recovery, compiler/runtime, numerical units and verification. Keep those out of initial strict core. A six-opcode decoder does not remove arithmetic or memory complexity. Avoid unary numeric chains for realistic floating-point computations; compare explicit numerical execution as separate track.

Memory model: N entities, L labels, b bytes/reference -> N*L*b bytes for fixed slots; CSR with E edges, offsets o bytes, references b bytes -> (N+1)*o+E*b before edge labels and attributes; dynamic edits may require extra storage or rebuild. At N=1e6,L=4,b=4: 16 MB fixed relations; E=32N yields 132 MB CSR with 4-byte offsets, before properties (this represents a different, higher-degree graph). Same E=4N gives 20 MB CSR. Dense all-pairs directed adjacency without self edges is N(N-1), about 4 TB at 1e6 and 4 bytes/edge. Implicit geometry can avoid explicit all-pairs storage. State with FP64 position, velocity, force (9 scalars) plus mass and charge (2) costs 88 MB per million entities before metadata. Precision, topology, alignment and double buffering may increase costs.

## Application atlas (hypotheses, not validated rankings)

| Domain | Candidate kernel | Suitability | Limitation / comparator |
|---|---|---|---|
| Graph analytics / knowledge graphs | BFS, traversal, sparse joins | high | GraphBLAS, optimized CSR |
| Constraint solving / symbolic rewriting | local propagation, graph rewrite | high | SAT/SMT, optimized rule engines |
| Discrete event / reaction networks | sparse queues, local changes | high | Gillespie / priority queues; stochastic correctness |
| Classical mechanics | contacts, constraints, sparse interaction | medium-high | optimized C++/GPU, dense arithmetic dominates some workloads |
| Molecular dynamics | neighbor lists, bonded topology, force accumulation | high for hybrid | LAMMPS/OpenMM/Anton; PME and neighbor rebuild |
| Reactive chemistry | changing bonds, reactive force fields | medium-high | reactive models, charge equilibration, validation |
| Biomolecules / proteins | topology, local interactions, MD | medium-high | OpenMM/Anton; folding is not just graph search |
| Materials / crystals | defects, adaptive interactions | medium | regular lattice implicit addressing often better |
| Spin systems | Ising/Heisenberg neighbors and Monte Carlo | medium-high | vectorized stencil/GPU; detailed balance |
| Plasma / PIC | particle sorting, deposition, grid gather | medium | field solver, charge conservation |
| Particle transport | event branching, geometry traversal | medium-high | Geant4; model fidelity, random streams |
| Nuclear structure | sparse basis transitions, decay networks | medium | many-body basis explosion; model-dependent |
| Lattice QCD | Wilson-Dirac stencil, sparse solvers | low-medium | QUDA, regular geometry, complex SU(3) arithmetic, communication |
| Atomic electronic structure | sparse operators, basis graphs | low-medium | DFT/HF/CC, dense/tensor kernels often dominate |
| Quantum many-body | sparse Hamiltonian, tensor network graph | low-medium | Hilbert space exponential in generic exact representation |
| Electromagnetic fields | adaptive mesh, sparse coupling | medium | regular FDTD/FFT often better |
| Fluids / CFD | adaptive mesh, particles, mesh adjacency | medium | solvers, communication, conservation |
| Cosmology / gravitation | tree traversal, adaptive interactions | medium | Barnes-Hut/FMM, long range, GPU |
| Multiscale physics | coupling interfaces and adaptive regions | high research value | model validity, boundary flux, scale separation |
| GNNs / sparse ML | message aggregation | medium-high | GRIP, GPU sparse/dense hybrids |
| Robotics / sensors | scene graphs, constraints, event streams | medium-high | real-time deadlines, safety, SENSILICA optional later |
| Databases / networking | joins, dependency graphs, routing | medium-high | optimized query engines, network ASICs |
| Dense GEMM / FFT / video codecs | regular arithmetic | low | CPU SIMD, GPU, specialized hardware usually favored |
| General desktop / OS | general software | low | ISA, ecosystem and numeric requirements |

All ratings provisional; no claim that a universal physical description follows from a universal computational representation. Elementary particles are quantum fields, not literal classical nodes. Nuclear, atomic, molecular and continuum regimes require different effective models, units, observables and validation; no automatic derivation from quarks to proteins.

## Quantitative model (illustrative, not measured)

Use max(F/P, B/W, dependent_latency, network_time) + nonoverlapped setup and synchronization as an optimistic time model, where F is operations, P sustained rate, B transferred bytes and W sustained bandwidth. Measure actual memory traffic, occupancy and overlap later. Amdahl speedup = 1/((1-f)+f/s+h) with baseline runtime normalized to one, accelerated fraction f, kernel speedup s, added overhead h. Example f=.8,s=10,h=.05 -> 3.03x; f=.2,s=10,h=.05 -> 1.15x; f=.2,s=10,h=.30 -> .89x (slower). At 32 million directed interactions, 16/32/64 bytes per interaction imply 0.512/1.024/2.048 GB per step; at hypothetical 100 GB/s sustained bandwidth, optimistic transfer times are 5.12/10.24/20.48 ms, excluding computation and latency. These are assumptions, not hardware forecasts. If a candidate needs extra graph metadata, traffic may increase. Compare energy per completed step including host, memory, I/O; no process-node or watt estimates before synthesis/calibration.

## Ordered gates (branch-local roadmap; no version bump)

0. Freeze scope, preserve unresolved work, record initial design and falsifiers.
1. Reproduce C/ASM reference, document canonical state and fixtures.
2. Build independent strict RTL (Icarus/Verilator), compare every transition and error to C, formal assertions, tests for invalid input and reset.
3. Synthesize Yosys generic cells, report FF/mux/memory mapping, then technology-specific synthesis under declared clock/PDK; do not equate generic cells with transistor counts.
4. Implement trace/cycle model and data layout sweeps, measure capacity and bank conflicts; compare same algorithms with strong C/SIMD/GPU when available.
5. Freeze graph and discrete workloads (BFS, dynamic topology, event queue, Ising), exact/statistical checks; include negative dense controls.
6. Freeze physics workloads: two-body and spring systems, Lennard-Jones MD, bonded molecules, neighbor rebuild, long range separately. Compare against conventional integrators and LAMMPS/OpenMM, matched precision, timestep, boundary conditions and force field. Track energy drift, momentum, force error, trajectories for short times and distributions for chaotic long times.
7. Explore hybrid numeric units and parallel scheduler with explicit semantics; compare strict vs hybrid, all costs and correctness.
8. Test multiscale interface on one bounded case; optional hydrogen spectrum/sparse Hamiltonian, small spin chain, simplified transport and lattice stencil; never call toy models full QCD or ab initio chemistry.
9. Physical design via open PDK / OpenROAD, report area, timing, power estimates and constraints; FPGA optional later, no chip fabrication assumed.

Progress rubric: count a gate only when its explicit acceptance test passes; planning != implementation != validation. Initial state: planning draft only; gates 1–9 unvalidated for this branch. Existing main evidence inherited, not independently reproduced. Do not publish performance claims until actual measured evidence.

## Prior-art screening (initial extracts, not full-text review)

- Anton 3 specialized MD network and compute pipelines: https://arxiv.org/abs/2201.08357
- Graphicionado specialized graph datapath/memory: https://doi.org/10.1109/MICRO.2016.7783759
- GRIP sparse aggregation and dense vertex work: https://sing.stanford.edu/site/assets/summaries/grip-ieeecomputer22.html
- GraphBLAS sparse algebra: https://graphblas.org/
- LAMMPS neighbor lists and long range: https://docs.lammps.org/stable/Developer_par_neigh.html ; https://docs.lammps.org/stable/Developer_par_long.html
- OpenMM reference: https://docs.openmm.org/latest/userguide/
- Geant4 particle models: https://geant4.web.cern.ch/about/
- QUDA lattice QCD: https://lattice.github.io/quda/
- Electronic-structure scaling: https://doi.org/10.1021/acs.jctc.3c00419
- Roofline: https://www2.eecs.berkeley.edu/Pubs/TechRpts/2008/EECS-2008-134.html
- RISC-V vector reference: https://docs.riscv.org/reference/isa/unpriv/v-st-ext

Next: independently reproduce ASM-002, then implement a minimal strict RTL core, before predicting superiority. All source links need audited reading levels and formal source records at integration.
