"""PCA P02 acceptance: hand scenarios, differential campaign, determinism and mutation power. Used by tests and `python -m architect p02`."""
import hashlib
import importlib.util
import json
import os
import sys

from .simulator import microcode as ref_mod
from .tests import oracle_p02 as ora_mod

SEED = 20261207
HERE = os.path.dirname(os.path.abspath(__file__))


class Rng:
    def __init__(self, s): self.s = s
    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & (2**64 - 1); z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & (2**64 - 1); z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & (2**64 - 1); return z ^ (z >> 31)
    def below(self, n): return self.next() % n
    def chance(self, pct): return self.below(100) < pct


# ---------------- hand scenarios (expected values worked out by hand) ----------------
def scenarios(mod, M, LoadError):
    out = []
    def chk(name, ok): out.append((name, bool(ok)))
    codes = lambda fn: (lambda: _code(fn, LoadError))
    # H1 chain with notify-if-changed
    m = M([0, 0, 0]); m.install(1, 0, [("LINK_READ", 1, 0, 0), ("READ_LOCAL", 2, 0), ("CMP", 3, 1, 2), ("WRITE_LOCAL", 0, 1), ("NOTIFY", 1, 1, 1), ("END",)])
    m.link(1, 0, 0); m.link(1, 1, 2); m.install(2, 0, [("WRITE_LOCAL", 0, 0), ("END",)]); m.poke(0, 0, 7)
    m.inject(1, 0); r1 = m.run(10); s = m.snapshot()
    chk("H1 first run propagates 7 to blocks 1 and 2", r1 == "QUIESCENT" and s[0][1][0][0] == 7 and s[0][2][0][0] == 7 and s[0][1][1] == 1 and s[0][2][1] == 1)
    m.inject(1, 0); m.run(10); s = m.snapshot()
    chk("H1 second run: equal value, no notify, version still increments on write", s[0][1][1] == 2 and s[0][2][1] == 1 and s[2] == (3, 3, 0, 0, 14))
    # H2 atomic abort on budget, drop, reset
    m = M([0], [3]); m.install(0, 0, [("WRITE_LOCAL", 0, 0), ("WRITE_LOCAL", 1, 0), ("ADD", 1, 0, 0), ("END",)]); m.inject(0, 9); m.run(5); s = m.snapshot()
    chk("H2 budget abort leaves no write, ERROR E-BUDGET, 3 steps", s[0][0] == ((0,) * 8, 0, "ERROR", "E-BUDGET") and s[2] == (1, 0, 1, 0, 3))
    m.inject(0, 9); m.run(5); chk("H2 event to ERROR block is dropped", m.snapshot()[2] == (2, 0, 1, 1, 3))
    m.reset_block(0); m.inject(0, 9); m.run(5); chk("H2 reset clears ERROR, abort repeats", m.snapshot()[2] == (3, 0, 2, 1, 6) and m.snapshot()[0][0][3] == "E-BUDGET")
    # H3 permission
    m = M([0, 1]); m.install(0, 0, [("LINK_READ", 1, 0, 0), ("WRITE_LOCAL", 0, 1), ("END",)]); m.link(0, 0, 1); m.poke(1, 0, 5); m.inject(0, 0); m.run(5)
    chk("H3 cross-domain LINK_READ without grant aborts E-PERM", m.snapshot()[0][0] == ((0,) * 8, 0, "ERROR", "E-PERM"))
    m.grant(0, 1); m.reset_block(0); m.inject(0, 0); m.run(5)
    chk("H3 with grant the read commits 5", m.snapshot()[0][0][0][0] == 5 and m.snapshot()[0][0][2] == "OK")
    m = M([0, 1]); m.install(0, 0, [("NOTIFY", 0, 0, 0), ("END",)]); m.link(0, 0, 1); m.inject(0, 1); m.run(5)
    chk("H3 cross-domain NOTIFY without grant aborts E-PERM", m.snapshot()[0][0][3] == "E-PERM" and m.snapshot()[1] == ())
    # H4 overflow
    m = M([0, 0], [16, 8]); m.install(0, 0, [("NOTIFY", 0, 0, 0)] * 9 + [("END",)]); m.link(0, 0, 1); m.inject(0, 1); m.run(3)
    chk("H4 nine notifications abort at commit (E-OVERFLOW), queue empty", m.snapshot()[0][0][3] == "E-OVERFLOW" and m.snapshot()[1] == ())
    m = M([0, 0], [16, 8]); m.install(0, 0, [("NOTIFY", 0, 0, 0)] * 8 + [("END",)]); m.link(0, 0, 1); m.inject(0, 1); m.step(); chk("H4 eight notifications commit and fill the queue", len(m.snapshot()[1]) == 8)
    chk("H4 host inject on a full queue returns OVERFLOW", m.inject(1, 5) == "OVERFLOW")
    m.run(100); chk("H4 events to a block without a program are dropped", m.snapshot()[2][3] == 8 and m.snapshot()[2][0] == 9)
    # H5 ping-pong cycle
    m = M([0, 0]); m.install(0, 0, [("NOTIFY", 0, 0, 0), ("END",)]); m.install(1, 0, [("NOTIFY", 0, 0, 0), ("END",)]); m.link(0, 0, 1); m.link(1, 0, 0); m.inject(0, 1)
    chk("H5 ping-pong stops at CYCLE_LIMIT with 10 processed and one queued", m.run(10) == "CYCLE_LIMIT" and m.snapshot()[2] == (10, 10, 0, 0, 20) and len(m.snapshot()[1]) == 1)
    # H6 cancel
    m = M([0, 0]); [m.inject(b, v) for b, v in ((0, 1), (1, 2), (0, 3), (1, 4))]
    chk("H6 cancel removes only that block's events and keeps order", m.cancel(0) == 2 and m.snapshot()[1] == ((1, 2), (1, 4)))
    # H7 read-your-writes versus committed LINK_READ
    m = M([0]); m.install(0, 0, [("WRITE_LOCAL", 0, 0), ("READ_LOCAL", 1, 0), ("ADD", 2, 1, 1), ("WRITE_LOCAL", 1, 2), ("LINK_READ", 3, 0, 0), ("WRITE_LOCAL", 2, 3), ("END",)]); m.link(0, 0, 0)
    m.inject(0, 21); m.run(2); w = m.snapshot()[0][0]
    chk("H7 READ_LOCAL sees staged 21 (w1=42) while LINK_READ sees committed 0 (w2=0)", w[0][:3] == (21, 42, 0) and w[1] == 1)
    # H8 wrap
    m = M([0]); m.install(0, 0, [("READ_LOCAL", 1, 1), ("ADD", 2, 0, 1), ("WRITE_LOCAL", 0, 2), ("END",)]); m.poke(0, 1, 1); m.inject(0, 0xFFFFFFFF); m.run(2)
    chk("H8 0xFFFFFFFF + 1 wraps to 0", m.snapshot()[0][0][0][0] == 0)
    # H9 CMP outcomes and conditional notify
    m = M([0]); m.install(0, 0, [("READ_LOCAL", 1, 0), ("CMP", 2, 0, 1), ("WRITE_LOCAL", 1, 2), ("END",)]); m.poke(0, 0, 5); res = []
    for p in (3, 5, 9): m.inject(0, p); m.run(2); res.append(m.snapshot()[0][0][0][1])
    chk("H9 CMP gives 1 (less), 0 (equal), 2 (greater)", res == [1, 0, 2])
    m = M([0, 0]); m.install(0, 0, [("READ_LOCAL", 1, 0), ("CMP", 2, 0, 1), ("NOTIFY", 0, 0, 1), ("END",)]); m.link(0, 0, 1); m.poke(0, 0, 4); m.inject(0, 4); m.step()
    a = len(m.snapshot()[1]); m.inject(0, 6); m.step(); chk("H9 NOTIFY if_changed: equal sends nothing, different sends one", a == 0 and len(m.snapshot()[1]) == 1)
    # H10 reduce
    m = M([0]); m.install(0, 0, [("REDUCE", 1, "SUM", 8), ("REDUCE", 2, "MAX", 5), ("REDUCE", 3, "MIN", 6), ("WRITE_LOCAL", 5, 1), ("WRITE_LOCAL", 6, 2), ("WRITE_LOCAL", 7, 3), ("END",)])
    for i, v in enumerate((1, 2, 3, 4, 0xFFFFFFFF)): m.poke(0, i, v)
    m.inject(0, 0); m.run(2); w = m.snapshot()[0][0][0]
    chk("H10 REDUCE SUM mod 2^32 = 9, MAX = 0xFFFFFFFF, MIN over six words = 0", w[5:] == (9, 0xFFFFFFFF, 0))
    # H12 load rejections and runtime abort codes
    m = M([0, 1]); good = [("END",)]
    chk("H12 load: wrong owner", _code(lambda: m.install(0, 1, good), LoadError) == "E-LOAD-OWNER")
    chk("H12 load: empty and 17-op programs", _code(lambda: m.install(0, 0, []), LoadError) == "E-LOAD-LEN" and _code(lambda: m.install(0, 0, [("END",)] * 17), LoadError) == "E-LOAD-LEN")
    chk("H12 load: unknown op, bad arity, bad if_changed", _code(lambda: m.install(0, 0, [("JUMP", 1)]), LoadError) == "E-LOAD-OP" and _code(lambda: m.install(0, 0, [("ADD", 0, 1)]), LoadError) == "E-LOAD-OP"
        and _code(lambda: m.install(0, 0, [("NOTIFY", 0, 0, 2)]), LoadError) == "E-LOAD-OP")
    chk("H12 load: register 4", _code(lambda: m.install(0, 0, [("ADD", 4, 0, 0)]), LoadError) == "E-LOAD-REG" and _code(lambda: m.install(0, 0, [("WRITE_LOCAL", 0, 4)]), LoadError) == "E-LOAD-REG")
    chk("H12 load: slot 4", _code(lambda: m.install(0, 0, [("LINK_READ", 0, 4, 0)]), LoadError) == "E-LOAD-SLOT" and _code(lambda: m.install(0, 0, [("NOTIFY", 4, 0, 0)]), LoadError) == "E-LOAD-SLOT")
    chk("H12 load: reduce count 0, 9 and op MEAN", all(_code(lambda c=c: m.install(0, 0, [("REDUCE", 0, c[0], c[1])]), LoadError) == "E-LOAD-COUNT" for c in (("SUM", 0), ("SUM", 9), ("MEAN", 3))))
    chk("H12 load: budgets 0 and 65", _code(lambda: M([0], [0]), LoadError) == "E-LOAD-BUDGET" and _code(lambda: M([0], [65]), LoadError) == "E-LOAD-BUDGET")
    for name, prog, link, want in (("E-RANGE", [("READ_LOCAL", 1, 8), ("END",)], None, "E-RANGE"), ("E-RANGE on LINK_READ", [("LINK_READ", 1, 0, 8), ("END",)], 0, "E-RANGE"),
                                   ("E-LINK", [("LINK_READ", 1, 1, 0), ("END",)], 0, "E-LINK"), ("E-NO-END", [("ADD", 1, 0, 0)], None, "E-NO-END")):
        m = M([0]); m.install(0, 0, prog)
        if link is not None: m.link(0, 0, link)
        m.inject(0, 0); m.run(2); chk("H12 runtime abort " + name, m.snapshot()[0][0][3] == want and m.snapshot()[0][0][0] == (0,) * 8)
    m = M([0]); chk("H12 host: unknown block and bad slot", _val(lambda: m.inject(1, 0)) and _val(lambda: m.cancel(-1)) and _val(lambda: m.link(0, 4, 0)))
    return out


def _code(fn, LoadError):
    try: fn()
    except LoadError as e: return e.code
    return None


def _val(fn):
    try: fn()
    except ValueError: return True
    return False


# ---------------- differential campaign ----------------
def gen_machine(rng, ref, ora):
    n = 2 + rng.below(5); owners = [rng.below(2) for _ in range(n)]; budgets = [1 + rng.below(12) for _ in range(n)]
    pair = (ref(owners, budgets), ora(owners, budgets)); log = [("cfg", owners, budgets)]
    def both(name, *a):
        res = []
        for m in pair:
            try: res.append(getattr(m, name)(*a))
            except ValueError as e: res.append(("ERR", getattr(e, "code", "ValueError")))
        return res
    for b in range(n):
        for s in range(4):
            if rng.chance(60): both("link", b, s, rng.below(n))
        for d in (0, 1):
            if rng.chance(20): both("grant", d, b)
        for w in range(8): both("poke", b, w, [0, 1, 2, 3, 0xFFFFFFFF, rng.next() & 0xFFFFFFFF][rng.below(6)])
        if rng.chance(92):
            ops = []
            for _ in range(1 + rng.below(12)):
                k = rng.below(7)
                if k == 0: ops.append(("READ_LOCAL", rng.below(4), rng.below(10)))
                elif k == 1: ops.append(("WRITE_LOCAL", rng.below(10), rng.below(4)))
                elif k == 2: ops.append(("ADD", rng.below(4), rng.below(4), rng.below(4)))
                elif k == 3: ops.append(("CMP", rng.below(4), rng.below(4), rng.below(4)))
                elif k == 4: ops.append(("LINK_READ", rng.below(4), rng.below(4), rng.below(10)))
                elif k == 5: ops.append(("REDUCE", rng.below(4), ("SUM", "MAX", "MIN")[rng.below(3)], 1 + rng.below(8)))
                else: ops.append(("NOTIFY", rng.below(4), rng.below(4), rng.below(2)))
            if rng.chance(85): ops.append(("END",))
            r = both("install", b, owners[b], ops[:16]); assert r[0] == r[1], ("install", r)
    return pair, both, n


def campaign(ref, ora, machines, events=30, max_steps=120, seed=SEED):
    rng = Rng(seed); stats = dict(machines=machines, steps=0, comparisons=0, divergences=0, outcomes={}, first_divergence=None)
    for mi in range(machines):
        (a, b), both, n = gen_machine(rng, ref, ora)
        for _ in range(events): r = both("inject", rng.below(n), rng.next() & 0xFFFFFFFF); assert r[0] == r[1]
        for t in range(max_steps):
            if rng.chance(3): r = both("cancel", rng.below(n)); stats["comparisons"] += 1; stats["divergences"] += r[0] != r[1]
            if rng.chance(5): both("reset_block", rng.below(n))
            if rng.chance(5): r = both("inject", rng.below(n), rng.next() & 0xFFFFFFFF); stats["comparisons"] += 1; stats["divergences"] += r[0] != r[1]
            o = both("step"); stats["steps"] += 1; stats["comparisons"] += 1
            key = o[0].split(":")[0] if o[0] in ("EMPTY", "DROPPED", "COMMIT") else o[0]
            stats["outcomes"][key] = stats["outcomes"].get(key, 0) + 1
            if o[0] != o[1] or a.snapshot() != b.snapshot():
                stats["divergences"] += 1
                if stats["first_divergence"] is None: stats["first_divergence"] = dict(machine=mi, step=t, ref=o[0], oracle=o[1])
                break
            if o[0] == "EMPTY": break
    return stats


def determinism(ref, machines=1000, seed=SEED + 1):
    bad = 0
    for k in range(machines):
        hashes = []
        for _ in range(2):
            rng = Rng(seed + k); (a, _o), both, n = gen_machine(rng, ref, ora_mod.OracleMachine)
            for _ in range(20): both("inject", rng.below(n), rng.next() & 0xFFFFFFFF)
            a.run(80); hashes.append(hashlib.sha256(repr(a.snapshot()).encode()).hexdigest())
        bad += hashes[0] != hashes[1]
    return bad


# ---------------- mutation power ----------------
MUTANTS = {
    "M1_no_staging_on_abort": ("        except _Abort as e:\n            self.c[\"steps\"] += steps;", "        except _Abort as e:\n            for w, v in staged.items(): blk.words[w] = v\n            self.c[\"steps\"] += steps;"),
    "M2_perm_check_off": ("                    if not self._allowed(blk, t): raise _Abort(\"E-PERM\")\n                    r[a[0]] = self.blocks[t].words[word(a[2])]", "                    r[a[0]] = self.blocks[t].words[word(a[2])]"),
    "M3_budget_off_by_one": ("if steps >= blk.budget: raise _Abort(\"E-BUDGET\")", "if steps > blk.budget: raise _Abort(\"E-BUDGET\")"),
    "M4_overflow_unchecked": ("if len(self.queue) + len(notes) > QUEUE_CAP: raise _Abort(\"E-OVERFLOW\")", "pass"),
    "M5_add_no_wrap": ("r[a[0]] = (r[a[1]] + r[a[2]]) & MASK", "r[a[0]] = (r[a[1]] + r[a[2]]) & 0xFFFFFFFFF"),
    "M6_notify_ignores_flag": ("if not a[2] or z != 0: notes.append", "if True: notes.append"),
    "M7_link_read_sees_staged": ("r[a[0]] = self.blocks[t].words[word(a[2])]", "r[a[0]] = staged.get(word(a[2]), self.blocks[t].words[word(a[2])]) if t == b else self.blocks[t].words[word(a[2])]"),
    "M8_cancel_drops_all": ("keep = deque(e for e in self.queue if e[0] != b)", "keep = deque()"),
}


def mutation(machines=300):
    src = open(os.path.join(HERE, "simulator", "microcode.py"), encoding="utf-8").read(); res = {}
    for name, (old, new) in MUTANTS.items():
        assert src.count(old) == 1, name
        spec = importlib.util.spec_from_loader("mut_" + name, loader=None); mod = importlib.util.module_from_spec(spec); exec(compile(src.replace(old, new), name, "exec"), mod.__dict__)
        sc = scenarios(mod, mod.Machine, mod.LoadError); failed_scn = [n for n, ok in sc if not ok]
        st = campaign(mod.Machine, ora_mod.OracleMachine, machines, seed=SEED + 7)
        res[name] = dict(failed_scenarios=len(failed_scn), divergences=st["divergences"], detected=bool(failed_scn) or st["divergences"] > 0)
    return res


def run_all(campaign_machines=3000):
    ref_sc = scenarios(ref_mod, ref_mod.Machine, ref_mod.LoadError); ora_sc = scenarios(ora_mod, ora_mod.OracleMachine, ora_mod.LoadError)
    st = campaign(ref_mod.Machine, ora_mod.OracleMachine, campaign_machines)
    codes_seen = set(); 
    for k in st["outcomes"]:
        if k.startswith("ABORT"): codes_seen.add(k.split(":")[1])
    aborts = sum(v for k, v in st["outcomes"].items() if k.startswith("ABORT")); events = sum(v for k, v in st["outcomes"].items() if k != "EMPTY")
    mut = mutation(); det = determinism(ref_mod.Machine)
    return dict(protocol="PCA-P02", profile="pca-microcode-0.1", seed=SEED,
                scenarios=dict(count=len(ref_sc), reference_failed=[n for n, ok in ref_sc if not ok], oracle_failed=[n for n, ok in ora_sc if not ok]),
                campaign=dict(machines=st["machines"], steps=st["steps"], comparisons=st["comparisons"], divergences=st["divergences"], first_divergence=st["first_divergence"],
                              outcomes=dict(sorted(st["outcomes"].items())), abort_share_of_processed_events=round(aborts / events, 4), abort_codes_seen=sorted(codes_seen)),
                determinism=dict(machines=1000, nondeterministic=det), mutants=mut,
                predictions=dict(P1_zero_divergences=st["divergences"] == 0, P2_scenarios_pass_both=not [1 for _, ok in ref_sc + ora_sc if not ok],
                                 P3_mutants_8_of_8=all(v["detected"] for v in mut.values()) and len(mut) == 8,
                                 P4_abort_share_20_to_70_percent=0.20 <= aborts / events <= 0.70))


if __name__ == "__main__": print(json.dumps(run_all(), indent=1))
