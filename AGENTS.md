# Agent contract — NOVA-X

Read README, UPSTREAM, HYPOTHESIS, ROADMAP, STATUS and the imported research documents before changing anything. Use English for repo docs. Preserve source provenance and exact upstream reference code. Keep NOVA and MATTER independent; never merge to their main branches from this project.

Research is evidence-first: freeze the question, expected outcome, falsifier, cases, tolerances, baseline and accounting before running. Every iteration records commands, seeds, checksums, raw outputs, limitations, negative results, what works and what does not. Distinguish hypothesis, analytical bound, simulated result, measured result, independent replication and proof. No novelty or priority claim without literature audit. Do not hide host work, fallback, memory, preprocessing or proof costs.

Follow the 12-gate roadmap in order; report implementation and validation percentages separately against the fixed denominator. An inherited result is not independent replication. Never invent tests, speedups, energy or completion. Keep reference and candidate implementations separate. Test exact and approximate cases with independent oracles. Reject unsupported input explicitly. Keep records append-only when adopting the clickbytes/research-boilerplate framework; do not reuse NOVA claim IDs.

Use research/<topic> branches for speculative work, review diff and run relevant checks before integrating. Author delegation (2026-12-06): merge each reviewed, passing NOVA-X iteration into main without waiting for manual approval; never merge failing or unverified code. Record status and plan the next gate in every iteration. Main holds the current documented state, not a promise of a released processor. No automatic changes to upstream or external release tags. Do not add hardware or physics extensions just to rescue a failed hypothesis.

At session start read STATUS.md and ROADMAP.md, verify current main and CI, then continue the first unaccepted gate. The previous branch documents remain historical and may mention upstream integration rules; this file governs NOVA-X.

PCA research is scoped under research/pca/; read its README, register and decision D-0001 before PCA work. Maintain its append-only local IDs, distinguish design-time physical capabilities from runtime plans, and freeze protocols before measurements. Do not count PCA planning as core gates or claim full boilerplate integration. Continue X06 as the next core gate; separate PCA work requires its own records and evidence.
