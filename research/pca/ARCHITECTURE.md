# Architecture and parameter space

## Three parameter classes
P: fixed at manufacture or synthesis. C: bounded boot/firmware/OS configuration within hardware capability. D: dynamic choice at runtime; changes must pay quiescence, migration, synchronization and validation costs. Every parameter has units, legal range, granularity, scope, mutability, dependencies, defaults and a cost model. A capability manifest is immutable for a run; a requested plan is validated against it. C/D cannot exceed P.

| Layer | P examples | C/D examples |
|---|---|---|
| Scalar CPU | ISA, number of cores, register width, pipeline, privilege support | enabled cores, affinities, scheduling |
| Vector/GPU | lane count, supported formats, register files, raster/texture units if provided | vector length, lane allocation, precision, kernel mapping |
| Memory | capacity, banks, technology, engine count, physical channels, ECC | block grouping, ownership, local program selection, mapping, allocation |
| Cache | SRAM capacity, supported coherence protocol, ports | way partition, scratchpad mode only if supported, eviction policy |
| Fabric | physical topology, link width, clock domains, routers | routes, virtual channels, QoS, logical overlay, congestion control |
| Storage | flash/media technology, controllers, I/O interfaces | cache, compression, deduplication, bounded offload |
| Network/I/O | MAC/PHY, physical ports, DMA engines | queue allocation, filtering and routing |
| Power | voltage/frequency envelope, thermal limits, power domains | DVFS states, sleep/gating, thermal throttling |
| Protection | MMU/IOMMU, privilege mechanisms, hardware capabilities | page tables, ACLs, memory domains, resource quotas |
| Runtime | supported execution engines and numeric formats | DELTA, QUOTIENT, REFINE or full execution; scheduler and placement |

## REL-TILE
A common composition interface, not necessarily an identical universal physical tile. Candidate optional components: scalar/vector/relational execution lanes, local SRAM or DRAM interface, register context, bounded shared microprogram store, event engine, guard and permission logic, reduction/commit, network interface/router. A memory tile can omit general execution; a scalar tile can omit active memory; an I/O tile may require fixed-function PHY. Different tile templates may coexist.

Fixed templates + optional reconfigurable regions + a control plane. Compare bus, crossbar, ring, 2D mesh, hierarchical and irregular networks. Use finite queues, routing/deadlock constraints, ownership and backpressure. Distinguish shared physical resource from logical allocation and from true FPGA/CGRA reconfiguration. A GPU is not just arbitrary vector lanes; graphics APIs and fixed functions must be modeled separately.

## Candidate extensions
- Adaptive precision under numeric contracts, exact integer/control semantics unchanged.
- Elastic cache where hardware exposes partitionable SRAM; explicit flush and migration.
- Active storage/network with separately authorized bounded programs; I/O and persistent durability cannot be assumed free.
- Process/data locality, migration and placement aware of dependency cuts.
- Virtual hardware composed of compatible engines and time slices; no fictional resources.
- Reactive execution, structural deduplication with verified identity and copy-on-write.
- Logical topology remapping, hardware hot paths in provisioned fabric, fault containment and remapping.
- Hierarchical composition from tile to bank to die/chiplet to machine to cluster; remote memory latency, consistency and network failure remain distinct.

## Profiles
Mobile, embedded, desktop, gaming, AI, scientific, database/server, cluster. Illustrative profiles allocate resources differently; none is optimized or benchmarked. Architecture may support different physical designs with stable software capability discovery. Runtime role changes are limited to each tile's physically installed operations. Fixed area, thermal and memory capacity constraints apply. An initial architecture generator should emit manifests and validate feasibility before any RTL generation.

## Compatibility
REL-ISA here means a candidate stable architectural contract spanning engine types, not replacement of six ASM-002 opcodes. URF describes logical execution; mapping to physical layouts, microcode and ISA is separate. REL-CPU / REL-GPU / REL-MEM / REL-STORE / REL-NET / REL-I/O are exploratory subsystems. Do not equate PIM with bit-level computation or tile fabric with a finished general-purpose CPU.
