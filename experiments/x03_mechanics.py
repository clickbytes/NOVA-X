"""X03: exact observable-preserving reduction of a bounded discrete mechanical model."""
from dataclasses import dataclass
from fractions import Fraction as F
from random import Random
import json

DT, K = F(1,8), F(1,3)

@dataclass(frozen=True)
class Particle:
    m: F
    x: F
    v: F

@dataclass(frozen=True)
class Aggregate:
    mass: F
    x: F
    v: F

def summarize(particles):
    if not particles or any(p.m <= 0 for p in particles):
        raise ValueError("positive nonempty masses required")
    mass = sum(p.m for p in particles)
    return Aggregate(mass, sum(p.m*p.x for p in particles)/mass,
                     sum(p.m*p.v for p in particles)/mass)

def full_step(particles, acceleration):
    forces = [F(0) for _ in particles]
    for i, p in enumerate(particles):
        for j in range(i+1,len(particles)):
            f = K*(particles[j].x-p.x)
            forces[i] += f
            forces[j] -= f
    out=[]
    for p,f in zip(particles,forces):
        v = p.v + DT*(f/p.m + acceleration(p.x))
        out.append(Particle(p.m,p.x+DT*v,v))
    return tuple(out)

def select_reduction(particles, *, field_kind, observable):
    if field_kind != "uniform" or observable != "center_and_velocity":
        raise ValueError("reduction outside declared contract")
    return summarize(particles)

def reduced_step(a, uniform_acceleration):
    v = a.v + DT*uniform_acceleration
    return Aggregate(a.mass,a.x+DT*v,v)

def initial(n,seed):
    r=Random(seed)
    return tuple(Particle(F(r.randint(1,5)),F(r.randint(-5,5)),F(r.randint(-3,3)))
                 for _ in range(n))

def energy(particles):
    return sum(p.m*p.v*p.v/2 for p in particles)+sum(
        K*(q.x-p.x)**2/2 for i,p in enumerate(particles) for q in particles[i+1:])

def expect_error(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("invalid reduction accepted")

def run():
    counts=dict(cases=0,exact_state_checks=0,full_pair_evaluations=0,
                full_particle_steps=0,reduced_steps=0,aggregate_input_particles=0)
    for n in (1,2,4,8,16):
        for seed in range(16):
            for h in (0,1,4,16):
                p=initial(n,seed)
                a=select_reduction(p,field_kind="uniform",observable="center_and_velocity")
                counts["cases"]+=1
                counts["aggregate_input_particles"]+=n
                for t in range(h+1):
                    assert summarize(p)==a,(n,seed,h,t)
                    counts["exact_state_checks"]+=1
                    if t<h:
                        acc=F(t%5-2,7)
                        p=full_step(p,lambda _x:acc)
                        a=reduced_step(a,acc)
                        counts["full_pair_evaluations"]+=n*(n-1)//2
                        counts["full_particle_steps"]+=n
                        counts["reduced_steps"]+=1
    a=tuple(Particle(F(1),F(x),F(0)) for x in (-1,1))
    b=tuple(Particle(F(1),F(x),F(0)) for x in (-2,2))
    assert summarize(a)==summarize(b)
    ea,eb=energy(a),energy(b)
    assert ea!=eb
    pa,pb=summarize(full_step(a,lambda x:x*x)),summarize(full_step(b,lambda x:x*x))
    assert pa.x!=pb.x
    for observable,field in (("center_and_velocity","quadratic"),("internal_energy","uniform"),
                             ("particle_state","uniform")):
        expect_error(lambda:select_reduction(a,field_kind=field,observable=observable))
    expect_error(lambda:select_reduction((),field_kind="uniform",observable="center_and_velocity"))
    expect_error(lambda:select_reduction((Particle(F(0),F(0),F(0)),),field_kind="uniform",observable="center_and_velocity"))
    return {"protocol":"X03","counts":counts,"negative_controls":{
        "same_initial_aggregate":True,"internal_energy":[str(ea),str(eb)],
        "next_center_quadratic_field":[str(pa.x),str(pb.x)],
        "invalid_requests_rejected":5},
        "limits":"Exact rational semi-implicit discrete model only. Pair counts are oracle costs, not speedup over optimized mechanics. Contract field kind is caller-declared, not inferred or independently verified."}

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
