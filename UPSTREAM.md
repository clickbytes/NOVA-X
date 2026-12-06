# Upstream and independence policy

Source: https://github.com/clickbytes/NOVA/tree/research/rel-processor
Pinned snapshot: bed7ee6df1459fb5a3d44b2b2df9f9f7f90d44a8
Original released baseline: NOVA v0.2.0, main commit 5e6eeb9bd3b2f26028be299f1eb59fb1355a8975.

NOVA-X is a separate repository initialized from an existing empty destination. The selected research documents, native C/ASM reference, licenses and selected historical artifacts are imported without semantic changes. The upstream history, release workflows, generated records, old prototypes and unrelated files are not mirrored. Some relative links inside historical documents refer to upstream-only files; consult the pinned source for those. This is a source-level derivative, not a GitHub fork-network relationship.

- NOVA maintains the fundamental REL language independently.
- MATTER continues to depend on its own pinned upstream NOVA revision; do not redirect it to NOVA-X.
- NOVA-X can import future upstream improvements only through explicit, recorded, reviewed updates. Preserve baseline snapshots and rerun conformance.
- Never push experimental changes to NOVA or MATTER without separate authorization.
- Preserve license notices, origin commit and original evidence scope. Do not copy upstream claims into NOVA-X as independently validated results.
- New work belongs here; the old NOVA research branch remains a historical reference, not deleted or merged.
