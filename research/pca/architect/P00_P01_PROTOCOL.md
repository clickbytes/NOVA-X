# PCA P00/P01 — Architect 0.1 protocol, before implementation

Records: PCA:I-0001 (iteration), PCA:Q-0001, PCA:T-0001, PCA:T-0002, PCA:D-0002. Written 2026-12-06 before any validator or model code existed. Frozen input: [experiments/p01_grid.json](experiments/p01_grid.json), grid id `PCA-P01-grid-0.1`, sha256 of LF-normalized bytes `ea13cf8feececc4e3fa6a35067aae8af71a8a5ce0852138d1d9c6c4261467351`. Core roadmap unchanged (6/12); X06 remains the next core gate.

Scope: a declarative machine manifest with a validator (P00) and an analytical, count-only sweep of active-memory capacity and granularity (P01). Not in scope: microcode semantics (P02), event or cycle simulation (P03), benchmarks B01-B12, classical/active/hybrid comparison, RESOLVE, time, energy, area or silicon claims. All results are consequences of the declared counting model, not measurements.

## P00 — manifest and validator

Schema `pca-architect-0.1`, JSON (standard library only; no YAML dependency). Sections by mutability class: `physical` (P, fixed at manufacture), `configurable` (C, fixed at boot), `dynamic` (D, selectable at runtime within P/C), optional `requests` (runtime change requests, evaluated in order against the accepted state). Every parameter is listed in a machine-readable registry with unit, type, range or enum, class, configuration point, dependencies and description; keys absent from the registry are rejected. Integer quantities carry the unit in the key (`_bytes`, `_bits`, `_w`); counts are dimensionless. Booleans are not integers.

Rejection codes (frozen): E-SCHEMA, E-UNKNOWN-KEY, E-MISSING, E-TYPE, E-RANGE, E-ENUM, E-POW2, E-DIVIDES, E-ALIGN, E-DESCRIPTOR, E-BLOCK-EXCEEDS-BANK, E-OVERCOMMIT, E-TOPOLOGY, E-DEPENDENCY, E-IMMUTABLE, E-BOOT-ONLY, E-CAPABILITY, E-EPOCH, E-RESERVATION, E-REQUEST. Warnings: W-IDLE-ENGINES (engines per bank exceed the largest number of blocks a bank holds), W-UNMODELED (accepted but unused by any 0.1 model, e.g. power budget), W-MICROCODE-NO-ENGINES.

Cross-field rules: capacity divisible by banks; logical block size a power of two >= 64 B; metadata per block >= declared descriptor bits / 8; block plus its metadata fits one bank (blocks never span banks in 0.1: spanning needs the P03 message model, so it is unsupported rather than impossible); payload, metadata and any reservation fit the bank capacity; mesh dimensions multiply to the declared endpoint count and endpoints >= banks + scalar cores (declared attachment assumption, not a physical law); dynamic modes subset of installed runtime modes; active engines, enabled vector lanes and precisions within installed ones. Runtime requests: any physical parameter → E-IMMUTABLE (a parameter change cannot create arithmetic units, lanes, banks or capacity); any boot-time parameter → E-BOOT-ONLY, except the logical block size when adaptive granularity was provisioned at boot, which must occur at an epoch boundary (E-EPOCH), target a legal power-of-two size within the provisioned range and fit old plus new descriptor tables in the boot-time metadata reservation (E-RESERVATION). An accepted granularity change reports its lower-bound metadata cost (new descriptor bytes written, peak co-resident descriptor bytes); payload movement is reported as unmodeled, never as free.

Negative controls: at least 20 invalid manifests or requests, each with one expected code, including: unknown key, bool as integer, negative and zero counts, non-power-of-two block, capacity not divisible by banks, descriptor larger than metadata, block larger than bank, payload overcommit, mesh without dimensions, wrong mesh product, ring with dimensions, uninstalled runtime mode, runtime change of vector lanes, banks and capacity, engine over-allocation, toggle of adaptive granularity at runtime, granularity change without provisioning, off-epoch change, out-of-range target, insufficient reservation, old `pca-draft-0` schema. Positive controls: translated plan example (completed), migrated `profiles/example.json`, every accepted sweep manifest.

## P01 — analytical memory sweep

Grid (from the frozen file): capacity 4, 16, 32, 64 GiB; logical block Gl 64 B, 256 B, 1 KiB, 4 KiB, 16 KiB, 64 KiB, 256 KiB, 1 MiB, 64 MiB; banks 4, 8, 16, 32, 64; engines per bank E 1, 2, 4, 8, 16; metadata m 8, 32, 128 B; activity f 1, 5, 10, 50, 100 %. 13,500 combinations per mode, before rejection. Two separate experiments, never mixed: equal payload (capacity is payload D; physical size derived) and equal physical (capacity is physical C; payload derived). Each row is generated as a manifest and passed through the P00 validator; rejection codes come from the validator.

Allocation model A0 (declared assumption): metadata co-located in the owning bank; blocks do not span banks; banks equal. Equal payload: N = ceil(D/Gl), at most ceil(N/banks) blocks per bank, physical = banks·ceil(N/banks)·(Gl+m). Equal physical: per-bank capacity Cb = C/banks, nb = floor(Cb/(Gl+m)) blocks per bank, N = banks·nb, payload N·Gl, metadata N·m, stranded C − N(Gl+m); nb = 0 is rejected. Conservation must hold exactly in integers.

Activity on the payload address space P = N·Gl (declared workload models). contiguous: one run of L = 8·ceil(f·P/8) bytes at the worst 8-byte-aligned offset, active blocks min(N, floor((Gl − 8 + L − 1)/Gl) + 1); aligned count also reported. random: each 8 B element independently changed with probability f. clustered (held-out): same with 256 B elements. Bernoulli active blocks N·(1 − (1 − f)^k), k = max(1, Gl/element); changed bytes f·P. Activation touches the block and its descriptor once: touched = active·(Gl + m), a lower bound that omits dispatch, queue, message and write-back costs. Zero activity is a control outside the grid.

Objectives per scenario (mode × capacity × activity × pattern = 120 scenarios, design variables Gl, banks, E, m): O1 capacity overhead, minimize: equal payload (physical − payload)/payload; equal physical (C − payload)/C. O2 touched bytes per changed byte, minimize. O3 busiest-engine touched bytes, balanced lower bound (Gl + m)·max(1, active/(banks·E)), 0 if idle, minimize. O4 total engines banks·E, a resource count standing in for unmodeled area, minimize. O5 dependency references per descriptor under DC-0 (fixed 56 bits; reference width max(1, bitlen(N − 1))), floor((8m − 56)/width), maximize. Also reported, not optimized: aligned contiguous count, single-bank hotspot upper bound (Gl + m)·ceil(min(ceil(active), max blocks per bank)/E), blocks per engine, DC-1 (100 bits) sensitivity.

Analyses: (a) full five-objective nondominated set per scenario; (b) F1 granularity front over (Gl, m, banks) with O1, O2, O5; (c) F2 engine front, O3 vs O4 over (banks, E) for each selected (Gl, m); (d) budgeted grid selection per mode × capacity × overhead budget {0.1, 1, 10 %} × minimum references {0, 1, 4}: feasible candidates (Gl, m, banks) minimize the geometric mean of O2 over training patterns (contiguous, random) × all five activities; deterministic tie-break overhead, −references, Gl, m, banks; then held-out regret = selected/best-feasible geometric mean on clustered. Engine count is not selected: no engine cost model exists. Dominance: a ≤ b on every objective and < on at least one; ties are kept. The selector is a bounded exhaustive grid search, not RESOLVE; its evaluation count (budget 30,000) and wall time are recorded.

## Predictions, written before results

Hand values computed with exact rationals independently of model code:

| Case | Expected |
|---|---|
| Equal payload 16 GiB, 4 KiB, 32 B | N 4,194,304; metadata 134,217,728 B; O1 1/128 |
| Equal physical 4 GiB, 4 banks, 64 B, 128 B | 22,369,620 blocks; payload 1,431,655,680; metadata 2,863,311,360; stranded 256 |
| Same, 64 banks | 22,369,600 blocks; payload 1,431,654,400; stranded 4,096 |
| Equal physical 16 GiB, 64 banks, 64 MiB, 8 B | 3 blocks/bank, 192 blocks; stranded 4,294,965,760; O1 = 1/4 exactly |
| Equal physical 4 GiB, 32 banks, 64 MiB, 8 B | 1 block/bank; O1 = 1/2 exactly |
| Random 8 B, f 1 %, 64 B / 8 B | O2 8.69122187685899 |
| Random 8 B, f 1 %, 1 KiB / 8 B | O2 72.94026161468913 |
| Random 8 B, f 50 %, 64 B / 256 B / 1 KiB (m 8) | O2 2.2412109375 / 2.062499999519787 / 2.015625 |
| Clustered 256 B, f 1 %, m 8, 64 B / 256 B / 1 KiB | O2 1.125 / 1.03125 / 3.9711833671875 |
| Contiguous 4 GiB, f 1 %, 64 MiB / 8 B | L 42,949,680; aligned 1, worst 2 blocks; O2 3.124999860301637 |
| DC-0 references | 16 GiB/4 KiB/32 B: 9; 4 GiB/64 MiB/8 B: 1; 4 GiB/1 MiB/8 B: 0 |

1. Rejections: 0 in equal payload; 75 in equal physical (4 GiB, 64 banks, 64 MiB blocks: block plus metadata exceeds the 64 MiB bank). W-IDLE-ENGINES on 210 equal-payload and 300 equal-physical rows.
2. Equal payload O1 = m/Gl exactly, independent of capacity and banks. Equal physical O1 is not monotone in Gl: 64 MiB blocks with co-located metadata strand 25-50 % of small banks.
3. Random 8 B at 1 %: no candidate with O1 <= 1 % reaches O2 < 70. The O2-minimizing block size moves from 64 B (f <= 10 %) to 64 MiB (f >= 50 %) because descriptor traffic dominates when nearly every block is active.
4. Equal-payload selections for every capacity: 0.1 % → 16 KiB/8 B (r=0), 64 KiB/32 B (r>=1); 1 % → 1 KiB/8 B (r=0), 4 KiB/32 B (r>=1); 10 % → 256 B/8 B (r=0), 1 KiB/32 B (r>=1). Equal physical selects the same (Gl, m). Held-out regret 1.0 in every case.
5. Engine dimension: for random patterns nearly all distinct banks·E values are on F2, a monotone trade P01 cannot resolve; with few active blocks (contiguous, coarse blocks, low activity) engines beyond the active count are dominated.
6. The five-objective nondominated sets are large; P01 alone does not identify a single sweet spot. Under DC-1, 8 B metadata cannot hold a descriptor.

## Acceptance (all required)

1. Registry completeness and unknown-key rejection; all negative controls rejected with the expected code; positive controls accepted.
2. 13,500 rows per mode, each accepted or rejected with a code; evaluations <= 30,000.
3. Exact capacity conservation in every accepted row; every hand value reproduced (integers exactly, floats within 1e-12 relative).
4. Controls: f = 0 gives zero active blocks and touched bytes; f = 100 % activates all N blocks; O2 >= 1 − 1e-12; O1 nondecreasing in m (both modes) and nonincreasing in Gl (equal payload).
5. An independent oracle module (no model imports) agrees: byte-level allocation, exhaustive subset and offset enumeration on scaled-down machines (exact rationals vs model within 1e-12), and closed-form recomputation of every grid row (integers exact, floats within 1e-9 relative).
6. Fast nondominated filter equals brute-force pairwise dominance on every scenario.
7. Row output sha256 identical across two local runs and on CI; floats use only IEEE arithmetic (no libm transcendental) so the hash is platform-independent.

Prediction errors are reported as wrong predictions, not hidden, and do not by themselves fail acceptance; an oracle disagreement does. Results go to `architect/results/` with command, grid hash, code commit, interpreter and platform. Limitations to restate: counting model only; touched bytes are a lower bound; engines have no cost model; descriptor widths are illustrative conventions; no host or hybrid baseline; equal-payload and equal-physical results are separate experiments.
