# Credits

This project is in the public domain (CC0 1.0, see [`LICENSE`](LICENSE)). It stands on the work of others, listed here with the licence under which their material is used. Their material is **not** in the public domain: it keeps its own licence, and the files that hold it are marked in [`REUSE.toml`](REUSE.toml).

## Material held in this repository

| Who | What | Where in this repository | Licence |
|---|---|---|---|
| Claire Xenia Wolf (PicoRV32) | PicoRV32 processor core, `picorv32.v`, with its licence text `PICORV32_COPYING`; pinned as YosysHQ commit `ef203c2b0a3fb793280f5114941416c425c5b461` (see `REPRODUCE.md`) | `rtl/third_party/` | ISC |

## Works this project builds on (cited, not copied)

- Claire Xenia Wolf, PicoRV32, a RISC-V processor core under the ISC licence (copyright 2015–2021), pinned in `REPRODUCE.md` and held in `rtl/third_party/`.
- NOVA, clickbytes/NOVA: the upstream project this repository was initialized from (see `UPSTREAM.md`); its licence is stated in that repository.
- The prior art named in `research/pca/LITERATURE_AUDIT_0.1.md` (processing in memory, CGRAs, autotuning, incremental computation, partition refinement, model reduction, capabilities), with the sources as listed there.
