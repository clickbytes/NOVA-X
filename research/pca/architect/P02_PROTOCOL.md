# PCA P02 — bounded microcode and event reference, protocol before implementation

Records: PCA:I-0002 (iteration), PCA:T-0003, PCA:Q-0002, PCA:D-0003. Written 2026-12-07 before any P02 code existed. Microcode profile version `pca-microcode-0.1`. This is a semantic reference with an independent oracle, not a timing model (P03) and not a core NOVA-X gate.

## Machine and limits (frozen)
Domains 0..3. Up to 16 blocks; each block has an owner domain, 8 local 32-bit words, a version counter, a program id, a status (OK or ERROR) with a sticky error code, up to 4 link slots (target block ids), and a per-invocation step budget (1..64).
Program store: immutable programs, each with an owner domain, 1..16 micro-ops. A program may be installed into a block only if its owner equals the block's owner (else rejected at load: E-LOAD-OWNER). A global FIFO event queue holds at most 8 events (target block, payload u32).
Grants: `(reader_domain, target_block)` pairs set by the host; a block may LINK_READ or NOTIFY a linked block iff the target is in the same domain or a grant exists.

## Micro-operations (4 registers r0..r3, u32; r0 starts as the event payload, r1..r3 start at 0; flag Z starts 0)
READ_LOCAL rd,w; WRITE_LOCAL w,rs; ADD rd,ra,rb (modulo 2^32); CMP rd,ra,rb (rd = 0 if equal, 1 if ra<rb, 2 if ra>rb, unsigned; Z := rd); LINK_READ rd,slot,w (reads the committed word of the linked block);
REDUCE rd,op,count (op SUM modulo 2^32 or MAX or MIN over local words 0..count-1, 1<=count<=8, sees staged writes); NOTIFY slot,rp,if_changed (enqueue an event for the linked block with payload rp; if if_changed is set, only when Z != 0); END.
WAIT and WAKE from the proposal are deliberately not implemented: they need saved continuation state and a fairness policy, deferred to P03.

## Invocation semantics
One event is processed at a time, to completion, in FIFO order (this is the scheduling policy; races between blocks cannot interleave). A step costs 1 per executed micro-op including END. Writes and notifications are staged: READ_LOCAL and REDUCE see the invocation's own staged writes (read-your-writes), LINK_READ sees only committed state.
At END the invocation commits atomically: staged writes are applied, the version increases by 1 if at least one WRITE_LOCAL executed, then notifications are appended in program order. If the queue lacks room for all staged notifications at commit, the whole invocation aborts (E-OVERFLOW) with no effect.
Abort conditions (no writes, no notifications, block status becomes ERROR with the code, counters updated): E-BUDGET (steps would exceed the budget), E-NO-END (program ends without END), E-RANGE (word index > 7), E-LINK (slot not linked), E-PERM (LINK_READ or NOTIFY target in another domain without grant), E-OVERFLOW.
An event for a block in ERROR is dropped and counted. Host API: `inject(block, payload)` (returns OVERFLOW if the queue is full, rejects unknown blocks), `cancel(block)` (removes queued events for the block, returns the count, keeps the order of the rest), `run(max_events)` (stops when the queue is empty or after max_events invocations; the latter returns CYCLE_LIMIT with the queue preserved),
`reset_block(b)` (clears ERROR, keeps words), `grant`, `link`, `install`. Invalid programs are rejected at install: register index > 3, unknown opcode, count outside 1..8, slot index > 3, more than 16 ops, budget outside 1..64 (E-LOAD-*).

## Observable state and comparison
Full state after every processed event: per block words, version, status, error; queue contents in order; counters (processed, committed, aborted, dropped, steps). Two executors are compared after every step.

## Executors
Reference: `architect/simulator/microcode.py` (in-place state with a staging overlay). Oracle: `architect/tests/oracle_p02.py`, written to import nothing from the reference and to use a different strategy: pure functional copy-and-swap on an immutable snapshot, dict-of-dicts layout. Both were written by the same author, so independence is limited; hand-computed scenarios and mutation testing compensate.

## Cases
- Hand scenarios H1-H12 with expected values worked out by hand: propagation along a chain with notify-if-changed; atomic abort after a staged write; cross-domain read without and with grant; overflow at commit and at host inject; two-block ping-pong cycle with run(10); cancel with order kept; read-your-writes versus committed LINK_READ; 0xFFFFFFFF+1 wrap; CMP three outcomes and conditional notify; REDUCE SUM/MAX/MIN; dropped event on an ERROR block and reset; the invalid-program rejections.
- Differential campaign: 3,000 random machines (2-6 blocks, 2 domains, random links and grants), random valid-syntax programs of 1-12 ops including deliberately bad word and slot indices, 30 random injected events, run in single-event steps to quiescence or 120 events; full-state comparison after every step.
- Determinism: 1,000 campaign machines executed twice by the reference, state hashes identical.
- Mutation power: 8 deliberately broken copies of the reference; each must fail at least one hand scenario or diverge in the campaign.

## Predictions (written before the run)
P1 zero divergences between reference and oracle in the campaign. P2 all hand scenarios pass in both executors. P3 8/8 mutants detected. P4 between 20% and 70% of processed events in the campaign end in an abort (random programs hit range, link and permission errors often).

## Acceptance
Hand scenarios pass in both executors, 0 divergences, determinism holds, 8/8 mutants detected, every abort code and every load rejection occurs at least once in the controls, results are reproducible by `python -m architect p02 --check`. Predictions reported with failures.

## Limits (frozen)
No timing, no concurrency (single scheduler), no WAIT/WAKE, no program mutation while running, no real memory sizes, no energy. Correctness of the specification itself is not proven; agreement of two executors by one author on finite cases shows consistency, not that the semantics are the right design.

## Amendment 1 (2026-12-07, before any P02 run)
Gap found while writing code: the protocol did not say what happens to an event for a block with no installed program. Rule fixed for both executors: the event is dropped and counted as dropped. Check order inside an operation, also fixed here: LINK_READ checks slot (E-LINK), then permission (E-PERM), then word range (E-RANGE); NOTIFY checks slot, then permission. A step is counted when an operation begins (the failing operation is counted; the operation that would exceed the budget is not). `processed` counts every popped event.

## Amendment 2 (2026-12-07, before any P02 run)
Load-error precedence when one operation has several simultaneous faults is unspecified; the campaign and hand scenarios only create single faults at load time, and runtime faults (word index, link, permission) are only produced during execution. A host helper `poke(block, word, value)` exists in both executors for test setup; it is not part of the microcode profile.
