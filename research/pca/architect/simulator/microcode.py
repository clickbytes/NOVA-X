"""PCA P02 reference executor for microcode profile pca-microcode-0.1 (see architect/P02_PROTOCOL.md).

In-place state with a per-invocation staging overlay. Standard library only. No timing is modelled.
"""
from collections import deque

WORDS, REGS, MAX_BLOCKS, MAX_OPS, QUEUE_CAP, SLOTS, MASK = 8, 4, 16, 16, 8, 4, 0xFFFFFFFF
OPS = {"READ_LOCAL": 2, "WRITE_LOCAL": 2, "ADD": 3, "CMP": 3, "LINK_READ": 3, "REDUCE": 3, "NOTIFY": 3, "END": 0}
ABORT_CODES = ("E-BUDGET", "E-NO-END", "E-RANGE", "E-LINK", "E-PERM", "E-OVERFLOW")


class LoadError(ValueError):
    def __init__(self, code): super().__init__(code); self.code = code


class Block:
    def __init__(self, owner, budget):
        self.owner, self.budget = owner, budget
        self.words = [0] * WORDS; self.version = 0; self.status = "OK"; self.error = ""
        self.links = [None] * SLOTS; self.program = None


class Machine:
    def __init__(self, owners, budgets=None):
        if not 1 <= len(owners) <= MAX_BLOCKS or any(type(o) is not int or not 0 <= o <= 3 for o in owners): raise ValueError("config")
        budgets = budgets or [8] * len(owners)
        if len(budgets) != len(owners) or any(type(b) is not int or not 1 <= b <= 64 for b in budgets): raise LoadError("E-LOAD-BUDGET")
        self.blocks = [Block(o, b) for o, b in zip(owners, budgets)]
        self.queue = deque(); self.grants = set()
        self.c = dict(processed=0, committed=0, aborted=0, dropped=0, steps=0)

    # ---- host API ----
    def install(self, b, owner, ops):
        blk = self._block(b)
        if owner != blk.owner: raise LoadError("E-LOAD-OWNER")
        if not 1 <= len(ops) <= MAX_OPS: raise LoadError("E-LOAD-LEN")
        for op in ops:
            name, *a = op
            if name not in OPS or len(a) != OPS[name]: raise LoadError("E-LOAD-OP")
            if name in ("READ_LOCAL", "LINK_READ", "REDUCE", "ADD", "CMP") and not 0 <= a[0] < REGS: raise LoadError("E-LOAD-REG")
            if name == "WRITE_LOCAL" and not 0 <= a[1] < REGS: raise LoadError("E-LOAD-REG")
            if name in ("ADD", "CMP") and not (0 <= a[1] < REGS and 0 <= a[2] < REGS): raise LoadError("E-LOAD-REG")
            if name == "LINK_READ" and not 0 <= a[1] < SLOTS: raise LoadError("E-LOAD-SLOT")
            if name == "NOTIFY" and not (0 <= a[0] < SLOTS): raise LoadError("E-LOAD-SLOT")
            if name == "NOTIFY" and not 0 <= a[1] < REGS: raise LoadError("E-LOAD-REG")
            if name == "NOTIFY" and a[2] not in (0, 1): raise LoadError("E-LOAD-OP")
            if name == "REDUCE" and (a[1] not in ("SUM", "MAX", "MIN") or not 1 <= a[2] <= WORDS): raise LoadError("E-LOAD-COUNT")
        blk.program = tuple(tuple(op) for op in ops)

    def link(self, b, slot, target):
        self._block(target)
        if not 0 <= slot < SLOTS: raise ValueError("slot")
        self._block(b).links[slot] = target

    def grant(self, domain, target): self._block(target); self.grants.add((domain, target))

    def inject(self, b, payload):
        self._block(b)
        if len(self.queue) >= QUEUE_CAP: return "OVERFLOW"
        self.queue.append((b, payload & MASK)); return "OK"

    def cancel(self, b):
        self._block(b); keep = deque(e for e in self.queue if e[0] != b); n = len(self.queue) - len(keep); self.queue = keep; return n

    def poke(self, b, w, v):  # test helper: host write of one committed word (no version change)
        self._block(b).words[w] = v & MASK

    def reset_block(self, b): blk = self._block(b); blk.status, blk.error = "OK", ""

    def run(self, max_events):
        n = 0
        while self.queue and n < max_events: self.step(); n += 1
        return "CYCLE_LIMIT" if self.queue and n >= max_events else "QUIESCENT"

    # ---- execution ----
    def _block(self, b):
        if type(b) is not int or not 0 <= b < len(self.blocks): raise ValueError("unknown block")
        return self.blocks[b]

    def _allowed(self, blk, target):
        return self.blocks[target].owner == blk.owner or (blk.owner, target) in self.grants

    def step(self):
        if not self.queue: return "EMPTY"
        b, payload = self.queue.popleft(); blk = self.blocks[b]; self.c["processed"] += 1
        if blk.status != "OK" or blk.program is None: self.c["dropped"] += 1; return "DROPPED"
        r = [payload, 0, 0, 0]; z = 0; staged = {}; notes = []; wrote = False; steps = 0; ended = False
        def word(w):
            if not 0 <= w < WORDS: raise _Abort("E-RANGE")
            return w
        def read(w): w = word(w); return staged.get(w, blk.words[w])
        try:
            for op in blk.program:
                if steps >= blk.budget: raise _Abort("E-BUDGET")
                steps += 1; name, *a = op
                if name == "END": ended = True; break
                if name == "READ_LOCAL": r[a[0]] = read(a[1])
                elif name == "WRITE_LOCAL": staged[word(a[0])] = r[a[1]]; wrote = True
                elif name == "ADD": r[a[0]] = (r[a[1]] + r[a[2]]) & MASK
                elif name == "CMP":
                    x, y = r[a[1]], r[a[2]]; r[a[0]] = z = 0 if x == y else 1 if x < y else 2
                elif name == "LINK_READ":
                    t = blk.links[a[1]]
                    if t is None: raise _Abort("E-LINK")
                    if not self._allowed(blk, t): raise _Abort("E-PERM")
                    r[a[0]] = self.blocks[t].words[word(a[2])]
                elif name == "REDUCE":
                    vals = [read(i) for i in range(a[2])]
                    r[a[0]] = (sum(vals) & MASK) if a[1] == "SUM" else max(vals) if a[1] == "MAX" else min(vals)
                else:  # NOTIFY
                    t = blk.links[a[0]]
                    if t is None: raise _Abort("E-LINK")
                    if not self._allowed(blk, t): raise _Abort("E-PERM")
                    if not a[2] or z != 0: notes.append((t, r[a[1]]))
            if not ended: raise _Abort("E-NO-END")
            if len(self.queue) + len(notes) > QUEUE_CAP: raise _Abort("E-OVERFLOW")
        except _Abort as e:
            self.c["steps"] += steps; self.c["aborted"] += 1; blk.status, blk.error = "ERROR", e.code; return "ABORT:" + e.code
        for w, v in staged.items(): blk.words[w] = v
        if wrote: blk.version += 1
        self.queue.extend(notes); self.c["steps"] += steps; self.c["committed"] += 1
        return "COMMIT"

    def snapshot(self):
        return (tuple((tuple(b.words), b.version, b.status, b.error) for b in self.blocks), tuple(self.queue),
                tuple(self.c[k] for k in ("processed", "committed", "aborted", "dropped", "steps")))


class _Abort(Exception):
    def __init__(self, code): self.code = code
