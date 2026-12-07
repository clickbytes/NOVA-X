"""PCA P02 independent oracle. Imports nothing from the reference.

Strategy differs on purpose: state is an immutable snapshot; each invocation runs on a private working copy of the block words (so own writes are
visible immediately) and the result is either swapped into a new snapshot (commit) or discarded (abort). Table-driven load validation, dict layout.
"""
LIMITS = dict(words=8, regs=4, ops=16, queue=8, slots=4, blocks=16)
MASK = 2**32 - 1
ARITY = {"READ_LOCAL": 2, "WRITE_LOCAL": 2, "ADD": 3, "CMP": 3, "LINK_READ": 3, "REDUCE": 3, "NOTIFY": 3, "END": 0}
# which operand positions are registers (checked at load)
REGPOS = {"READ_LOCAL": (0,), "WRITE_LOCAL": (1,), "ADD": (0, 1, 2), "CMP": (0, 1, 2), "LINK_READ": (0,), "REDUCE": (0,), "NOTIFY": (1,), "END": ()}


class LoadError(ValueError):
    def __init__(self, code): super().__init__(code); self.code = code


class OracleMachine:
    def __init__(self, owners, budgets=None):
        if not 1 <= len(owners) <= LIMITS["blocks"] or any(type(o) is not int or o < 0 or o > 3 for o in owners): raise ValueError("config")
        budgets = budgets or [8] * len(owners)
        if len(budgets) != len(owners) or any(type(b) is not int or b < 1 or b > 64 for b in budgets): raise LoadError("E-LOAD-BUDGET")
        self.cfg = {"owner": tuple(owners), "budget": tuple(budgets)}
        self.st = {"words": tuple((0,) * 8 for _ in owners), "version": (0,) * len(owners), "status": ("OK",) * len(owners), "error": ("",) * len(owners),
                   "queue": (), "ctr": (0, 0, 0, 0, 0)}
        self.links = [[None] * 4 for _ in owners]; self.prog = [None] * len(owners); self.grants = frozenset()

    # ---- helpers ----
    def _chk(self, b):
        if type(b) is not int or b < 0 or b >= len(self.cfg["owner"]): raise ValueError("unknown block")

    def _replace(self, key, idx, value):
        t = list(self.st[key]); t[idx] = value; self.st = dict(self.st, **{key: tuple(t)})

    # ---- host API ----
    def install(self, b, owner, ops):
        self._chk(b)
        if owner != self.cfg["owner"][b]: raise LoadError("E-LOAD-OWNER")
        if len(ops) < 1 or len(ops) > LIMITS["ops"]: raise LoadError("E-LOAD-LEN")
        for op in ops:
            nm = op[0]; args = op[1:]
            if nm not in ARITY or len(args) != ARITY[nm]: raise LoadError("E-LOAD-OP")
            if any(not 0 <= args[i] < 4 for i in REGPOS[nm]): raise LoadError("E-LOAD-REG")
            if nm == "LINK_READ" and not 0 <= args[1] < 4: raise LoadError("E-LOAD-SLOT")
            if nm == "NOTIFY":
                if not 0 <= args[0] < 4: raise LoadError("E-LOAD-SLOT")
                if args[2] not in (0, 1): raise LoadError("E-LOAD-OP")
            if nm == "REDUCE" and not (args[1] in ("SUM", "MAX", "MIN") and 1 <= args[2] <= 8): raise LoadError("E-LOAD-COUNT")
        self.prog[b] = [tuple(o) for o in ops]

    def link(self, b, slot, target):
        self._chk(b); self._chk(target)
        if not 0 <= slot < 4: raise ValueError("slot")
        self.links[b][slot] = target

    def grant(self, domain, target): self._chk(target); self.grants = self.grants | {(domain, target)}

    def poke(self, b, w, v):
        self._chk(b); ws = list(self.st["words"][b]); ws[w] = v & MASK; self._replace("words", b, tuple(ws))

    def inject(self, b, payload):
        self._chk(b)
        if len(self.st["queue"]) >= LIMITS["queue"]: return "OVERFLOW"
        self.st = dict(self.st, queue=self.st["queue"] + ((b, payload & MASK),)); return "OK"

    def cancel(self, b):
        self._chk(b); q = tuple(e for e in self.st["queue"] if e[0] != b); n = len(self.st["queue"]) - len(q); self.st = dict(self.st, queue=q); return n

    def reset_block(self, b): self._chk(b); self._replace("status", b, "OK"); self._replace("error", b, "")

    def run(self, max_events):
        done = 0
        while self.st["queue"] and done < max_events: self.step(); done += 1
        return "CYCLE_LIMIT" if (self.st["queue"] and done >= max_events) else "QUIESCENT"

    def snapshot(self):
        s = self.st
        return (tuple((s["words"][i], s["version"][i], s["status"][i], s["error"][i]) for i in range(len(s["words"]))), s["queue"], s["ctr"])

    # ---- one event: pure computation on a working copy, then swap ----
    def step(self):
        s = self.st
        if not s["queue"]: return "EMPTY"
        (b, payload), rest = s["queue"][0], s["queue"][1:]
        c = list(s["ctr"]); c[0] += 1
        prog = self.prog[b]
        if s["status"][b] != "OK" or prog is None:
            c[3] += 1; self.st = dict(s, queue=rest, ctr=tuple(c)); return "DROPPED"
        res = self._execute(b, payload, s, len(rest))
        if res[0] == "abort":
            _, code, steps = res; c[2] += 1; c[4] += steps
            st2 = dict(s, queue=rest, ctr=tuple(c)); self.st = st2
            self._replace("status", b, "ERROR"); self._replace("error", b, code); return "ABORT:" + code
        _, work, wrote, notes, steps = res
        c[1] += 1; c[4] += steps
        self.st = dict(s, queue=rest + tuple(notes), ctr=tuple(c))
        self._replace("words", b, tuple(work))
        if wrote: self._replace("version", b, s["version"][b] + 1)
        return "COMMIT"

    def _execute(self, b, payload, s, qlen):
        owner = self.cfg["owner"]; budget = self.cfg["budget"][b]
        reg = [payload, 0, 0, 0]; z = 0; work = list(s["words"][b]); notes = []; wrote = False
        for n, op in enumerate(self.prog[b], 1):
            if n > budget: return ("abort", "E-BUDGET", n - 1)
            k = op[0]
            if k == "END":
                if qlen + len(notes) > LIMITS["queue"]: return ("abort", "E-OVERFLOW", n)
                return ("ok", work, wrote, notes, n)
            if k in ("READ_LOCAL", "WRITE_LOCAL"):
                w = op[2] if k == "READ_LOCAL" else op[1]
                if not 0 <= w < 8: return ("abort", "E-RANGE", n)
                if k == "READ_LOCAL": reg[op[1]] = work[w]
                else: work[w] = reg[op[2]]; wrote = True
            elif k == "ADD": reg[op[1]] = (reg[op[2]] + reg[op[3]]) % 2**32
            elif k == "CMP":
                x, y = reg[op[2]], reg[op[3]]; z = (x > y) + (x != y); reg[op[1]] = z
            elif k == "LINK_READ":
                t = self.links[b][op[2]]
                if t is None: return ("abort", "E-LINK", n)
                if not (owner[t] == owner[b] or (owner[b], t) in self.grants): return ("abort", "E-PERM", n)
                if not 0 <= op[3] < 8: return ("abort", "E-RANGE", n)
                reg[op[1]] = s["words"][t][op[3]]
            elif k == "REDUCE":
                vs = work[:op[3]]
                reg[op[1]] = sum(vs) % 2**32 if op[2] == "SUM" else (max(vs) if op[2] == "MAX" else min(vs))
            elif k == "NOTIFY":
                t = self.links[b][op[1]]
                if t is None: return ("abort", "E-LINK", n)
                if not (owner[t] == owner[b] or (owner[b], t) in self.grants): return ("abort", "E-PERM", n)
                if op[3] == 0 or z != 0: notes.append((t, reg[op[2]]))
        return ("abort", "E-NO-END", len(self.prog[b]))
