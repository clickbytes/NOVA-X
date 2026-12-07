# NOVA-X Architect 0.1

An environment for describing, validating and comparing parameterized machines before building any hardware. Version 0.1 covers P00 (machine manifest and validator) and P01 (analytical active-memory capacity and granularity sweep). Scope and structure: [PCA:D-0002](../decisions/D-0002.md). Protocol, frozen before implementation: [P00_P01_PROTOCOL.md](P00_P01_PROTOCOL.md). Iteration record: [PCA:I-0001](../iterations/I-0001.md).

Status: an analytical counting tool. It does not simulate execution or estimate time, energy, area or silicon, and it does not compare against a conventional host. Python standard library only.

## Use

From `research/pca`:

```sh
python3 -m architect validate architect/profiles/plan-example.json   # P00: JSON report, exit 1 if rejected
python3 -m architect test                                            # oracle and acceptance tests
python3 -m architect sweep                                           # P01: writes architect/results/
python3 -m architect sweep --check                                   # recompute and compare with committed results
```

## Layout

| Path | Content |
|---|---|
| `schema/parameters.json` | Parameter registry: unit, type, range or enum, class (P physical, C boot-time, D runtime), configuration point, dependencies |
| `schema/validator.py` | P00 validator: unknown keys, types, ranges, capacity and bank fit, descriptor fit, fabric attachment, capabilities, runtime requests |
| `profiles/` | Translated plan example (completed and literal), migrated `pca-draft-0` profile, runtime-request demonstration |
| `model/memory.py` | P01 counting model: bank-local allocation, contiguous and Bernoulli activity, touched bytes, engines, dependency references |
| `optimizer/` | Grid generation, nondominated filtering and budgeted grid selection (not RESOLVE) |
| `visualization/charts.py` | Dependency-free SVG charts |
| `experiments/p01_grid.json` | Frozen P01 grid, patterns, descriptor conventions and selection rule |
| `results/` | Raw rows (gzip CSV), summary JSON with command, grid hash, commit and platform, charts |
| `tests/` | Independent oracle (no model imports), negative controls, full-grid acceptance |

`simulator/microcode.py` (P02) is a semantic reference with an independent oracle in `tests/oracle_p02.py`; there is still no timing, fabric or compute model (P03) and nothing here estimates time, energy or area. Run `python3 -m architect p02 --check` ([protocol](P02_PROTOCOL.md), [report](P02_REPORT.md)).

## Manifest in one paragraph

A `pca-architect-0.1` manifest has `physical` (P), `configurable` (C) and `dynamic` (D) sections and optional runtime `requests`. Integer quantities carry the unit in the key (`capacity_bytes`, `link_width_bits`). A runtime request can never change a physical parameter (E-IMMUTABLE): extra lanes, engines, banks or capacity cannot be created by a parameter change. Boot-time parameters are fixed (E-BOOT-ONLY), except the logical block size when adaptive granularity was provisioned at boot; such a change must happen at an epoch boundary and fit old plus new descriptor tables in the reservation, and its metadata cost is reported while payload movement is reported as unmodeled, never free. See the protocol for all rejection codes.

P03: `model/trace.py` is a charged-cost toy trace model with an independent oracle in `tests/oracle_p03.py`; run `python3 -m architect p03 --check` ([protocol](P03_PROTOCOL.md), [report](P03_REPORT.md)). Costs are declared parameters, not measurements.

P04: `optimizer/selector.py` calibrated selector and `p04_campaign.py`; run `python3 -m architect p04 --check` ([protocol](P04_PROTOCOL.md), [report](P04_REPORT.md)). Result is negative.
