"""X02: exact finite-horizon observable quotient for deterministic machines."""
from dataclasses import dataclass
from itertools import product
from statistics import median
from time import perf_counter_ns
from math import ceil
import json

@dataclass(frozen=True)
class Machine:
    next_state: tuple
    observation: tuple
    def __post_init__(self):
        n = len(self.observation)
        if not n or len(self.next_state) != n:
            raise ValueError("invalid state count")
        if not self.next_state[0]:
            raise ValueError("empty alphabet")
        k = len(self.next_state[0])
        if any(len(row) != k or any(type(s) is not int or not 0 <= s < n for s in row)
               for row in self.next_state):
            raise ValueError("invalid transition")

def intern(keys):
    ids, reps, mapping = {}, [], []
    for i, key in enumerate(keys):
        if key not in ids:
            ids[key] = len(reps)
            reps.append(i)
        mapping.append(ids[key])
    return tuple(mapping), tuple(reps)

@dataclass(frozen=True)
class Layer:
    mapping: tuple
    observations: tuple
    transitions: tuple

def compile_quotient(machine, horizon):
    if type(horizon) is not int or horizon < 0:
        raise ValueError("invalid horizon")
    mapping, reps = intern(machine.observation)
    layers = [Layer(mapping, tuple(machine.observation[s] for s in reps), ())]
    for _ in range(horizon):
        prev = layers[-1].mapping
        signatures = ((obs, tuple(prev[t] for t in row))
                      for obs, row in zip(machine.observation, machine.next_state))
        mapping, reps = intern(signatures)
        layers.append(Layer(mapping, tuple(machine.observation[s] for s in reps),
                            tuple(tuple(prev[t] for t in machine.next_state[s]) for s in reps)))
    return tuple(layers)

def direct(machine, state, word):
    result = [machine.observation[state]]
    for a in word:
        state = machine.next_state[state][a]
        result.append(machine.observation[state])
    return tuple(result)

def execute(layers, state, word):
    h = len(layers)-1
    if len(word) > h or type(state) is not int or not 0 <= state < len(layers[h].mapping):
        raise ValueError("state or horizon")
    c = layers[h].mapping[state]
    out = [layers[h].observations[c]]
    for a in word:
        row = layers[h].transitions[c]
        if type(a) is not int or not 0 <= a < len(row):
            raise ValueError("invalid symbol")
        c = row[a]
        h -= 1
        out.append(layers[h].observations[c])
    return tuple(out)

def check_machine(machine, horizon, counts):
    layers = compile_quotient(machine,horizon)
    n = len(machine.observation)
    k = len(machine.next_state[0])
    counts["layers"] += 1
    counts["state_scans"] += n*(horizon+1)
    counts["edge_scans"] += n*k*horizon
    counts["representative_transition_cells"] += sum(len(l.transitions)*k for l in layers)
    # Full trace enumeration is independent of the signature recurrence.
    words = tuple(product(range(k),repeat=horizon))
    signatures = []
    for s in range(n):
        traces = tuple(direct(machine,s,w) for w in words)
        signatures.append(traces)
        for w, expected in zip(words,traces):
            assert execute(layers,s,w) == expected, (machine,horizon,s,w)
            counts["trace_checks"] += 1
            counts["oracle_transitions"] += len(w)
    m = layers[-1].mapping
    for s in range(n):
        for t in range(n):
            assert (m[s]==m[t]) == (signatures[s]==signatures[t])
            counts["pair_checks"] += 1
    for h in range(1,len(layers)):
        l, prev = layers[h],layers[h-1]
        for s,row in enumerate(machine.next_state):
            assert l.transitions[l.mapping[s]] == tuple(prev.mapping[t] for t in row)
            counts["transition_checks"] += len(row)

def ring(n, unique=False):
    return Machine(tuple(((i+1)%n,(i+2)%n) for i in range(n)),
                   tuple(i if unique else i%2 for i in range(n)))

def expect_error(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("invalid request accepted")

def run():
    counts = dict(machines=0,layers=0,state_scans=0,edge_scans=0,
                  representative_transition_cells=0,trace_checks=0,oracle_transitions=0,
                  pair_checks=0,transition_checks=0)
    for n in (1,2,3):
        for flat in product(range(n),repeat=2*n):
            rows = tuple(tuple(flat[i:i+2]) for i in range(0,2*n,2))
            for obs in product(range(2),repeat=n):
                machine = Machine(rows,obs)
                counts["machines"] += 1
                for h in range(4):
                    check_machine(machine,h,counts)
    redundant = compile_quotient(ring(64),8)
    unique = compile_quotient(ring(64,True),8)
    assert all(len(l.observations)==2 for l in redundant)
    assert all(len(l.observations)==64 for l in unique)
    chain = Machine(((1,1),(2,2),(2,2)),(0,0,1))
    delayed = compile_quotient(chain,2)
    assert delayed[0].mapping[0]==delayed[0].mapping[1]
    assert delayed[1].mapping[0]!=delayed[1].mapping[1]
    expect_error(lambda: Machine(((1,),),(0,)))
    expect_error(lambda: compile_quotient(chain,-1))
    expect_error(lambda: execute(delayed,0,(2,)))
    expect_error(lambda: execute(delayed,0,(0,0,0)))
    expect_error(lambda: execute(delayed,-1,()))
    m = ring(4096)
    queries = tuple((i,tuple((i>>b)&1 for b in range(8))) for i in range(4096))
    setup, direct_times, reduced_times = [],[],[]
    for _ in range(5):
        t = perf_counter_ns()
        q = compile_quotient(m,8)
        setup.append(perf_counter_ns()-t)
        t = perf_counter_ns()
        expected = tuple(direct(m,s,w) for s,w in queries)
        direct_times.append(perf_counter_ns()-t)
        t = perf_counter_ns()
        actual = tuple(execute(q,s,w) for s,w in queries)
        reduced_times.append(perf_counter_ns()-t)
        assert actual == expected
    st,dt,rt=map(median,(setup,direct_times,reduced_times))
    saved=(dt-rt)/len(queries)
    return {"protocol":"X02", "counts":counts,
            "controls":{"redundant":[len(l.observations) for l in redundant],
                        "unique":[len(l.observations) for l in unique],
                        "delayed":[len(l.observations) for l in delayed],
                        "invalid_requests_rejected":5},
            "cost":{"queries_per_rep":len(queries),"setup_ns":setup,"direct_ns":direct_times,
                    "reduced_ns":reduced_times,"median_setup_ns":st,"median_direct_ns":dt,
                    "median_reduced_ns":rt,"break_even_queries":ceil(st/saved) if saved>0 else None,
                    "direct_transition_cells":8192,
                    "quotient_transition_cells":sum(len(l.transitions)*2 for l in q),
                    "all_layer_mapping_cells":sum(len(l.mapping) for l in q),
                    "note":"Logical entries; no Python RSS or hardware speed claim."}}
if __name__=="__main__":
    print(json.dumps(run(),indent=2))
