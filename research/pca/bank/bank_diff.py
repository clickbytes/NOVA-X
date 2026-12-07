"""PCA P05 driver: generate vectors, run reference (P02) and the Verilated RTL, compare. Usage: python3 bank_diff.py <rtl-binary> [N] [--hand]"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from architect.simulator import microcode as M
from architect.p02_campaign import Rng

OPS = {"END": 0, "READ_LOCAL": 1, "WRITE_LOCAL": 2, "ADD": 3, "CMP": 4}
CODE = {None: 0, "E-BUDGET": 1, "E-NO-END": 2, "E-RANGE": 3}
SEED = 20261208


def encode(op):
    n = op[0]
    if n == "END": return 0
    if n == "READ_LOCAL": f = (op[1], op[2], 0)
    elif n == "WRITE_LOCAL": f = (op[1], op[2], 0)
    else: f = (op[1], op[2], op[3])
    return (OPS[n] << 12) | (f[0] << 8) | (f[1] << 4) | f[2]


def gen(rng):
    budget = 1 + rng.below(16); n = 1 + rng.below(16); ops = []
    for _ in range(n):
        k = rng.below(4)
        if k == 0: ops.append(("READ_LOCAL", rng.below(4), rng.below(10)))
        elif k == 1: ops.append(("WRITE_LOCAL", rng.below(10), rng.below(4)))
        elif k == 2: ops.append(("ADD", rng.below(4), rng.below(4), rng.below(4)))
        else: ops.append(("CMP", rng.below(4), rng.below(4), rng.below(4)))
    ops = ops[:15] + [("END",)] if rng.chance(85) else ops
    if rng.chance(85) and ops[-1][0] != "END": ops[-1] = ("END",)
    words = [[0, 1, 2, 3, 0xFFFFFFFF, rng.next() & 0xFFFFFFFF][rng.below(6)] for _ in range(8)]
    return budget, ops, rng.next() & 0xFFFFFFFF, words


def hand():
    z = [0] * 8
    return [(1, [("END",)], 0, z), (5, [("ADD", 1, 0, 0)], 0, z), (1, [("ADD", 1, 0, 0), ("END",)], 0, z), (5, [("READ_LOCAL", 1, 8), ("END",)], 0, z),
            (5, [("WRITE_LOCAL", 9, 0), ("END",)], 0, z), (8, [("READ_LOCAL", 1, 0), ("ADD", 2, 0, 1), ("WRITE_LOCAL", 1, 2), ("END",)], 0xFFFFFFFF, [1] + [0] * 7)]


def reference(v):
    budget, ops, payload, words = v
    m = M.Machine([0], [budget]); m.install(0, 0, ops)
    for i, w in enumerate(words): m.poke(0, i, w)
    m.inject(0, payload); m.run(5); s = m.snapshot(); b = s[0][0]
    code = CODE[b[3] or None]
    return (code, s[2][4], 1 if (code == 0 and b[1] > 0) else 0, list(b[0]))


def line(v):
    budget, ops, payload, words = v
    enc = [encode(o) for o in ops] + [0] * (16 - len(ops))
    return f"{budget} {len(ops)} {payload:x} " + " ".join(f"{e:x}" for e in enc) + " " + " ".join(f"{w:x}" for w in words)


def run(binary, vecs):
    out = subprocess.run([binary], input="\n".join(line(v) for v in vecs) + "\n", capture_output=True, text=True, check=True).stdout.split("\n")
    res = []
    for l in out:
        if not l: continue
        p = l.split()
        res.append((int(p[0]), int(p[1]), int(p[2]), [int(x) for x in p[3:11]]) if p[0] != "HANG" else None)
    return res


if __name__ == "__main__":
    binary = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    rng = Rng(SEED); vecs = hand() + [gen(rng) for _ in range(n)]
    got = run(binary, vecs); exp = [reference(v) for v in vecs]
    mism = [i for i, (a, b) in enumerate(zip(got, exp)) if a != b]
    dist = {}
    for e in exp: dist[e[0]] = dist.get(e[0], 0) + 1
    print(json.dumps(dict(vectors=len(vecs), hand=len(hand()), mismatches=len(mism), first=mism[:3], outcome_distribution={str(k): v for k, v in sorted(dist.items())}, seed=SEED)))
    if mism:
        i = mism[0]; print("first mismatch", vecs[i], "rtl", got[i], "ref", exp[i], file=sys.stderr)
    sys.exit(1 if mism else 0)
