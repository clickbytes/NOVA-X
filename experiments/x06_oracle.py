"""X06 independent oracle: exact rational evolution, path enumeration, tail-lemma checks.

Imports nothing from the candidate. All arithmetic is fractions.Fraction.
lam: list of Fractions (per-cell coefficient); u0: list of Fractions;
events: list of (t, j, amp) with amp a Fraction, applied to state u_t before step t+1.
"""
from fractions import Fraction as F


def evolve(n, lam, u0, a, b, H, events):
    """Explicit tridiagonal matrix as (row, col, coefficient) triples; full state, no reduction."""
    triples = []
    for i in range(n):
        if i > 0:
            triples.append((i, i - 1, lam[i]))
        triples.append((i, i, 1 - 2 * lam[i]))
        if i < n - 1:
            triples.append((i, i + 1, lam[i]))
    u = [F(x) for x in u0]
    for t in range(H):
        for te, j, amp in events:
            if te == t:
                u[j] += amp
        new = [F(0)] * n
        for i, j, c in triples:
            new[i] += c * u[j]
        u = new
    return sum(u[a:b + 1], F(0)) / (b - a + 1)


def enum_paths(n, lam, i, m):
    """All killed nearest-neighbour paths of length m from cell i: yields (end, probability)."""
    if m == 0:
        yield i, F(1)
        return
    for d, w in ((-1, lam[i]), (0, 1 - 2 * lam[i]), (1, lam[i])):
        k = i + d
        if 0 <= k < n and w != 0:
            for end, p in enum_paths(n, lam, k, m - 1):
                yield end, w * p


def by_paths(n, lam, u0, a, b, H, events):
    """Feynman-Kac by brute-force enumeration of every path (tiny cases only)."""
    total = F(0)
    for i in range(a, b + 1):
        for end, p in enum_paths(n, lam, i, H):
            total += p * u0[end]
        for te, j, amp in events:
            for end, p in enum_paths(n, lam, i, H - te):
                if end == j:
                    total += amp * p
    return total / (b - a + 1)


def hand_checks():
    """Hand-computed values; returns list of (name, ok)."""
    q4 = F(1, 4)
    out = []
    lam = [q4] * 8
    d3 = [F(0)] * 8
    d3[3] = F(1)
    # one step of a delta at cell 3, lambda=1/4: (1/4, 1/2, 1/4) on cells 2,3,4
    out.append(("spread-left", evolve(8, lam, d3, 2, 2, 1, []) == q4))
    out.append(("spread-centre", evolve(8, lam, d3, 3, 3, 1, []) == F(1, 2)))
    out.append(("spread-right", evolve(8, lam, d3, 4, 4, 1, []) == q4))
    out.append(("outside-untouched", evolve(8, lam, d3, 6, 6, 1, []) == 0))
    d0 = [F(0)] * 8
    d0[0] = F(1)
    # delta at the boundary cell: 1/2 stays, 1/4 leaks out through the zero boundary
    out.append(("boundary-keep", evolve(8, lam, d0, 0, 0, 1, []) == F(1, 2)))
    out.append(("boundary-leak", evolve(8, lam, d0, 0, 1, 1, []) == (F(1, 2) + q4) / 2))
    # event: unit source at cell 3 added before the only step
    out.append(("event-before-step", evolve(8, lam, [F(0)] * 8, 3, 3, 1, [(0, 3, F(1))]) == F(1, 2)))
    # lambda = 1/2 two steps from a delta: (1/4, 1/2, 1/4) after two steps on cells 2,3,4 -> checks zero centre coefficient
    half = [F(1, 2)] * 8
    out.append(("half-two-steps", evolve(8, half, d3, 3, 3, 2, []) == F(1, 2)))
    return out


def exit_probability(lam_step, x, m, two_sided):
    """Exact P(max_{s<=m}|S_s| >= x) (two-sided) or P(max_{s<=m} S_s >= x) (one-sided)
    for the symmetric lazy walk with step probability lam_step each way, by exact DP."""
    lo = -x if two_sided else -(m + 1)
    dist = {0: F(1)}
    hit = F(0)
    for _ in range(m):
        nd = {}
        for pos, p in dist.items():
            for d, w in ((-1, lam_step), (0, 1 - 2 * lam_step), (1, lam_step)):
                if w == 0:
                    continue
                k = pos + d
                if k >= x or (two_sided and k <= lo):
                    hit += p * w
                else:
                    nd[k] = nd.get(k, F(0)) + p * w
        dist = nd
    return hit


def endpoint_tail(lam_step, d, m):
    """Exact P(S_m >= d) for the unkilled walk (bounds P_i(X_m = j) for |j-i| >= d)."""
    dist = {0: F(1)}
    for _ in range(m):
        nd = {}
        for pos, p in dist.items():
            for dd, w in ((-1, lam_step), (0, 1 - 2 * lam_step), (1, lam_step)):
                if w != 0:
                    nd[pos + dd] = nd.get(pos + dd, F(0)) + p * w
        dist = nd
    return sum((p for pos, p in dist.items() if pos >= d), F(0))
