# URF candidate: universal relational execution format

Status: proposal, not adopted ISA, validated performance, or physical theory. Extends the processor research track without changing frozen ASM-002 or main. URF is a working name; no novelty or trademark claim. Outstanding upstream Q-0009/Q-0010/Q-0012/T-0002 remain unchanged; local IDs only. The purpose is to test a common executable representation, not force all data into an explicit graph.

## Core abstraction

An indexed typed state space S, a relation domain D (possibly n-ary, weighted, implicit, dynamic or dense), and bounded typed operator K. An execution descriptor states (D, inputs, outputs, K, reduction/conflict policy, schedule semantics, numerical contract, resource bounds). For each output index j, combine contributions from eligible tuples in D, then commit according to the declared state semantics. This is a pattern, not a claim that every algorithm is a single reduction. Iteration, control flow, event processing, topology mutation, random draws, and allocation are explicit separate operations. Higher-order operators compile to verified bounded kernels; no free host-side computation. Equations and physics models remain libraries.

## Logical schema (candidate, versioned separately from NOVA)

- Type: scalar bool/int/float/complex, vector, tensor, reference, tuple; fixed-width encoding, shape, optional dimensional units, missing/zero distinction. Numeric rounding/overflow/NaN and complex operations defined. Initial reference supports bool, u32, f64; complex via explicit pair and arithmetic.
- Space: index extents or entity IDs, stable identity, validity mask, partition.
- Field: typed values over one or several spaces, ownership and access mode, time level.
- Relation: ordered tuples of arity k with optional typed attributes and multiplicity; explicit COO/CSR, fixed slots, dense product, affine/stencil, spatial predicate, factorized/tensor or bounded generator. Set vs bag semantics, duplicate handling, order, missing semantics, and enumeration completeness defined. Implicit does not mean free: construction, search and evaluation cost counted. Arbitrary host callbacks forbidden for initial executable profile.
- Operator: typed expression bytecode, read/write fields, input/output index maps, declared effects, bounded loops/control, explicit RNG stream, optional reduction identity and order. Opaque native kernels are separately reported fallback.
- Schedule: dependency edges, snapshot vs ordered writes vs reduction, barriers, time step/event queue, partition/ownership, reproducibility contract, cancellation/error/resource policy.
- Layout: logical independent of physical layout. Candidate backends select dense row/column, SoA, CSR/COO, bitsets, tiles, implicit strides, adaptive layouts. Conversion time, memory, capacity failures and traffic counted.
- Metadata: schema version, model/version, units, precision, tolerances, input hashes, numerical method, provenance. Not all metadata must travel per instruction. No automatic cross-scale physics.

Logical URF text/JSON for inspection; later canonical binary descriptors (header, type/space/field/relation/operator/schedule tables, aligned buffers), explicit endian, sizes, bounds, version negotiation; no fixed bit layout until semantics and coverage pass. Stream compact descriptors + bulk arrays, not JSON on chip. Separate logical IR, physical layout plan and native ISA.

## Execution algebra candidate

Six *families*, not six replacement opcodes: SELECT/ITERATE (domain enumeration/filter), GATHER (indexed fields), APPLY (typed scalar/vector/complex kernel), REDUCE (sum/min/max/boolean/custom bounded associative operator, with explicit order), COMMIT (snapshot/ordered/scatter update), CONTROL (loop/branch/event/alloc/sync). Original NEW GET SET COPY JEQ HALT stay untouched as structural reference. Candidate families must be expanded to explicit executable semantics and costed. Test a narrower pure six-opcode lowering as comparator; numeric microcode/units as separate hardware option. Floating addition is not associative in finite precision; deterministic order and tolerance contract required. Scatter conflicting updates without declared reducer/order are invalid. Randomness keyed by stream and logical event/index rather than physical thread when reproducibility needed.

Examples: BFS = CSR frontier + Boolean OR reduction; dense GEMM = implicit (i,j,k) domain + multiply-add reduction over k; FDTD = affine stencil + double buffer; Lennard-Jones MD = spatial neighbor tuples + pair force + per-particle reduction + integrator; chemical reaction = n-ary species stoichiometry + propensity + event scheduling; sparse Hamiltonian = basis index tuples + complex weighted multiply/reduce + eigensolver iteration; changing topology = explicit mutation phase plus index rebuild. Attention = blocked dense/factorized relation + stable softmax and contractions, not explicit all-pairs graph. Exact generic quantum states remain exponentially large; URF cannot remove that scaling.

## Hardware sweet spot

Descriptor front end -> domain/iterator generator -> address/gather engines -> typed numeric lanes and predicates -> reduction/commit -> banked local state + DMA/interconnect. Separate control/event plane and data plane. Start CPU reference, then one iterator + gather + reduce pipeline in RTL; no speculative full processor. Dense mode should avoid storing relation IDs; sparse mode should avoid scanning zeros when semantics permit; event mode should not scan untouched state. Add specialized units only when trace evidence justifies them. Compare single universal pipeline vs multiple engines; count routing, arbitration, buffers, synchronization, clock/area/energy, compiler and fallback costs. A workload may use CPU/GPU fallback but cannot be counted as native coverage. No free oracle for spatial neighborhoods or quantum solvers.

## Evaluation candidate (freeze manifest before measurements)

24 workload categories, each with a concrete small and scalable representative, independent baseline, held-out size/structure, correctness and resources. Candidate cases: BFS; graph join; constraint propagation; discrete event queue; two-body/spring; LJ neighbor force; reactive bond update; reaction-network SSA; biomolecular bonded forces; crystal defect; spin Monte Carlo; PIC deposit/gather; particle transport; sparse nuclear basis; lattice QCD stencil; atomic basis integral/solver; small quantum Hamiltonian; FDTD; CFD stencil/adaptive mesh; Barnes-Hut; coupled coarse/fine model; GNN aggregation; GEMM/FFT (separate required cases); general control/desktop-like workload. This is a draft queue, not preregistered results. Freeze exact baselines and case count, seeds, compiler options, accuracy and resource thresholds before first result. Report both per-case and per-category; no cherry-picking. Baselines: optimized C/CPU SIMD, GPU where appropriate, GraphBLAS, MLIR/TACO-generated kernels and domain implementations where available. Same algorithm and matched quality for architecture comparison; algorithmic optimization as separately labeled comparison. Include setup, conversion, transfer, compilation amortization, runtime, memory and fallbacks.

Three separate hypotheses:
H-U1 semantic coverage: >=20/24 categories have all frozen required cases executed in URF without new domain-specific primitives or hidden host work, matching reference tolerances. This is 83.3%, an aspirational threshold, not an observed result.
H-U2 practical parity: >=20/24 categories are within 1.25x baseline end-to-end time at matched resource class and quality, no hidden fallback; report geometric mean and worst case. This is a separate, deliberately difficult target, not implied by H-U1.
H-U3 specialization: at least three frozen categories achieve >=2x end-to-end speedup or <=0.5x energy-to-solution at matched precision and hardware constraints; report which metric and all other costs, no mixing simulated and measured results. Defer energy claims until calibrated RTL/PDK or physical evidence. Thresholds require author approval and preregistration. Also report fraction of baseline runtime covered, independent from count of supported categories. Dense controls may refute H-U2; that is useful. Compare strict REL, URF software, standard IR, hybrid RTL and best available baseline; report separate evidence levels.

## Prior art (official page extracts inspected; not a full literature or novelty audit)

- GraphBLAS https://graphblas.org/ : sparse matrix/vector algorithms generalized by semirings; graph algebra comparator.
- MLIR https://mlir.llvm.org/docs/Dialects/Linalg/ and https://mlir.llvm.org/docs/Dialects/SparseTensorOps/ : structured iteration/indexing and sparse tensor lowering; compare IR rather than reinvent without evidence.
- TACO https://www.csail.mit.edu/research/taco-tensor-algebra-compiler and https://tensor-compiler.org/docs/optimization.html : dense/sparse tensor format and loop generation.
- Legion https://legion.stanford.edu/overview/index.html : logical regions, access privileges, data movement and locality.
- Kokkos https://kokkos.org/kokkos-core-wiki/ProgrammingGuide/ProgrammingModel.html : execution and memory abstractions.
These establish precedents for individual abstractions. Potential differentiator is a demonstrably small executable contract spanning dense, sparse, dynamic and event domains, coupled to a measurable native hardware mapping. No novelty established.

## Next bounded iteration

1. Preserve ASM-002 exact semantics and independently rerun reference tests.
2. Freeze URF subset: index spaces, dense/CSR/affine domains, f64/u32/bool, gather/apply/reduce/snapshot; reject unsupported features, no silent fallback.
3. Build executable reference + descriptor validator and independent oracles for BFS, stencil, GEMM and pair-force; add one n-ary relation and one dynamic event test only after base passes.
4. Trace real counts (bytes, operations, dependency stalls, layout conversion). Compare standard implementations. Determine whether shared format adds value before RTL.
5. Freeze descriptor encoding and map one minimal pipeline to RTL; separate from strict ASM-002 RTL task in existing roadmap. No release or merge to main.

Progress: concept document only, 0% executable URF implementation, 0% independent performance validation. No repo gates executed via connector. Main unchanged. Integrate records only through a future version branch, with reserved identifiers and author approval.
