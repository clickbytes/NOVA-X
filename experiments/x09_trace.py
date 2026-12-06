"""X09 D3 trace evidence: operation mix of the four X04 URF kernel families, taken from urf0 counters.

Counts only; no timing. Sizes and seeds are fixed here and are part of the X09 protocol.
"""
import json
from random import Random
from urf0 import Field, Descriptor, execute
from x04_urf import csr, L, D


def count(d, fields):
    _, c = execute(d, fields)
    return c


def families():
    rng = Random(20261206)
    out = {}
    n = 64
    rows = [[j for j in range(n) if j != i and rng.random() < 0.1] for i in range(n)]
    dom = csr([r + [i] for i, r in enumerate(rows)])
    out["bfs_step"] = count(D(dom, "v", "bool", n, (0, 0, 1), L("v", 0, 1, 0), "or"),
                            {"v": Field("bool", tuple(rng.random() < 0.2 for _ in range(n)))})
    m = k = nn = 16
    a = tuple(float(rng.randint(-4, 4)) for _ in range(m * k))
    b = tuple(float(rng.randint(-4, 4)) for _ in range(k * nn))
    out["gemm"] = count(D(("dense", (m, nn, k)), "c", "f64", m * nn, (0, nn, 1, 0),
                          ("mul", L("a", 0, k, 0, 1), L("b", 0, 0, 1, nn))),
                        {"a": Field("f64", a), "b": Field("f64", b)})
    out["stencil"] = count(D(("affine", n, (-1, 0, 1)), "x", "f64", n, (0, 1, 0),
                             ("mul", L("x", 0, 0, 1), L("w", 0, 1, 0))),
                           {"x": Field("f64", tuple(rng.uniform(-2, 2) for _ in range(n))),
                            "w": Field("f64", tuple(1 / 3 for _ in range(n)))})
    prows = [[j for j in range(n) if j != i] for i in range(n)]
    out["pair_force"] = count(D(csr(prows), "f", "f64", n, (0, 1, 0),
                                ("mul", ("lit", "f64", 0.25), ("sub", L("x", 0, 0, 1), L("x", 0, 1, 0)))),
                              {"x": Field("f64", tuple(rng.uniform(-2, 2) for _ in range(n)))})
    return out


def main():
    fam = families()
    table = {}
    for name, c in fam.items():
        t = c["tuples"]
        table[name] = dict(c, loads_per_tuple=round(c["loads"] / t, 3), ops_per_tuple=round(c["primitive_ops"] / t, 3),
                           reductions_per_tuple=round(c["reductions"] / t, 3),
                           loads_share_of_events=round(c["loads"] / (c["loads"] + c["primitive_ops"] + c["reductions"] + c["output_writes"]), 3))
    print(json.dumps({"protocol": "X09-trace", "seed": 20261206, "families": table}, indent=2))


if __name__ == "__main__":
    main()
