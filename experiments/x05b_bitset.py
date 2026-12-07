"""X05b: bitset-reuse dynamic transitive closure baseline versus the unchanged X05 implementations. Protocol: X05B_PROTOCOL.md."""
import json
from itertools import product
from statistics import median
from time import perf_counter_ns
from x05_delta import Graph, floyd, graph_topology, verify_graph

SEED = 20261206


class Rng:
    def __init__(self, s): self.s = s
    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & (2**64 - 1); z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & (2**64 - 1); z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & (2**64 - 1); return z ^ (z >> 31)
    def below(self, n): return self.next() % n


class BitsetClosure:
    """rows[i] is the bitmask of nodes reachable from i (i included)."""
    def __init__(self, adj, mode="bitset"):
        n = len(adj)
        if not (n > 0 and all(type(j) is int and 0 <= j < n for row in adj for j in row)): raise ValueError("invalid input")
        self.adj = [set(r) for r in adj]; self.setup = {}; self.count = {}; self.rows = [self._bfs(i, None) for i in range(n)]
    def _bfs(self, s, affected):
        new = 1 << s; seen = {s}; stack = [s]
        while stack:
            y = stack.pop()
            for w in self.adj[y]:
                if affected is not None and w not in affected: new |= self.rows[w]; continue
                if w not in seen: seen.add(w); new |= 1 << w; stack.append(w)
        return new
    def update(self, u, v, present):
        n = len(self.adj)
        if not (type(u) is int and type(v) is int and 0 <= u < n and 0 <= v < n and type(present) is bool): raise ValueError("invalid input")
        c = self.count
        if (v in self.adj[u]) == present: c["noops"] = c.get("noops", 0) + 1; return
        bit = 1 << u
        if present:
            self.adj[u].add(v); rv = self.rows[v]
            for x in range(n):
                if self.rows[x] & bit: self.rows[x] |= rv; c["row_ors"] = c.get("row_ors", 0) + 1
        else:
            self.adj[u].remove(v); affected = {x for x in range(n) if self.rows[x] & bit}
            for x in sorted(affected): c["affected_sources"] = c.get("affected_sources", 0) + 1; self.rows[x] = self._bfs(x, affected)
    def as_sets(self): return [set(j for j in range(len(self.rows)) if r >> j & 1) for r in self.rows]
    def storage(self): return len(self.rows) * ((len(self.rows) + 63) // 64)  # 64-bit words, one row per node


def check(g, expected): assert g.as_sets() == expected


def correctness():
    cases = 0
    for bits in range(512):
        adj = [{j for j in range(3) if bits & (1 << (3 * i + j))} for i in range(3)]
        for u, v, p in product(range(3), range(3), (False, True)):
            g = BitsetClosure(adj); check(g, floyd(adj)); g.update(u, v, p)
            upd = [set(r) for r in adj]; (upd[u].add if p else upd[u].discard)(v); check(g, floyd(upd)); cases += 1
    rng = Rng(SEED)
    for _ in range(400):
        n = 7; adj = [{j for j in range(n) if rng.below(5) == 0} for _ in range(n)]; g = BitsetClosure(adj); ref = [set(r) for r in adj]
        for _ in range(12):
            u, v, p = rng.below(n), rng.below(n), bool(rng.below(2)); g.update(u, v, p); (ref[u].add if p else ref[u].discard)(v); check(g, floyd(ref)); cases += 1
    return cases


def workloads():
    w = {}
    for kind in ("local", "chain", "cycle"): w[kind] = (graph_topology(kind), [(7, 8, bool(i % 2)) for i in range(64)])
    rng = Rng(SEED ^ 5); n = 128; adj = [{rng.below(n) for _ in range(2)} for _ in range(n)]
    w["random_sparse"] = (adj, [(rng.below(n), rng.below(n), bool(rng.below(2))) for _ in range(64)])
    return w


def timed(adj, updates):
    ref = Graph(adj, "full"); expected = []
    for u in updates: ref.update(*u); expected.append([set(r) for r in ref.rows])
    makers = {"affected": lambda: Graph(adj, "affected"), "delta": lambda: Graph(adj, "delta"), "bitset": lambda: BitsetClosure(adj)}
    data = {m: [] for m in makers}; setup = {m: [] for m in makers}; storage = {}
    names = list(makers)
    for rep in range(5):
        for m in names[rep % 3:] + names[:rep % 3]:
            t = perf_counter_ns(); obj = makers[m](); setup[m].append(perf_counter_ns() - t)
            t = perf_counter_ns()
            for u in updates: obj.update(*u)
            data[m].append(perf_counter_ns() - t)
            if m == "bitset": check(obj, expected[-1]); storage[m] = obj.storage()
            else: verify_graph(obj, expected[-1]); storage[m] = obj.storage()
    med = {m: median(data[m]) for m in makers}
    # full per-update correctness of each implementation, outside the timed region
    for m in makers:
        obj = makers[m]()
        for k, u in enumerate(updates): obj.update(*u); (check if m == "bitset" else verify_graph)(obj, expected[k])
    return dict(median_updates_ns=med, median_setup_ns={m: median(setup[m]) for m in makers}, storage_entries=storage,
                affected_over_bitset=round(med["affected"] / med["bitset"], 3), delta_over_bitset=round(med["delta"] / med["bitset"], 3))


def main():
    cases = correctness(); res = {k: timed(*v) for k, v in workloads().items()}
    P1 = all(r["delta_over_bitset"] > 1 for r in res.values())
    P2 = all(res[k]["affected_over_bitset"] >= 2 for k in ("local", "chain", "random_sparse")) and res["cycle"]["affected_over_bitset"] >= 1
    P3 = all(r["storage_entries"]["bitset"] <= r["storage_entries"]["delta"] for r in res.values())
    print(json.dumps(dict(protocol="X05b", correctness_cases=cases, workloads=res, predictions=dict(P1_faster_than_delta_everywhere=P1, P2_2x_over_affected=P2, P3_storage_not_larger=P3),
                          limits="Python timing on a shared runner; 128 nodes; no C implementation; bitsets rely on CPython big-int speed; no Italiano/Roditty-Zwick/Henzinger-King algorithm implemented."), indent=1))


if __name__ == "__main__": main()
