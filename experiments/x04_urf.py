"""X04 independent reference cases and invalid-descriptor controls."""
from urf0 import Field,Descriptor,execute
from collections import deque
from itertools import product
from random import Random
from math import isclose
import json

def csr(rows):
    offsets=[0]; cols=[]
    for row in rows:
        cols.extend(row); offsets.append(len(cols))
    return ("csr",len(rows),tuple(offsets),tuple(cols))

def L(name,*idx): return ("load",name,idx)
def D(dom,out,kind,size,index,expr,red="sum"):
    return Descriptor(dom,out,kind,size,index,expr,red)

def run():
    rng=Random(20261206)
    counts=dict(bfs=0,gemm=0,stencil=0,pair_force=0,checks=0,negative=0,extra=0)
    ops=dict(tuples=0,loads=0,primitive_ops=0,reductions=0,output_writes=0)
    topology=0
    def call(d,fields):
        result,c=execute(d,fields)
        for k,v in c.items(): ops[k]+=v
        return result
    for bits in range(512):
        rows=[[j for j in range(3) if bits & (1<<(3*i+j))] for i in range(3)]
        dom=csr([row+[i] for i,row in enumerate(rows)])
        topology+=len(dom[2])+len(dom[3])
        d=D(dom,"v","bool",3,(0,0,1),L("v",0,1,0),"or")
        for start in range(3):
            v={"v":Field("bool",tuple(i==start for i in range(3)))}
            for _ in range(3): v=call(d,v)
            seen={start}; queue=deque([start])
            while queue:
                for j in rows[queue.popleft()]:
                    if j not in seen: seen.add(j);queue.append(j)
            assert v["v"].values==tuple(i in seen for i in range(3))
            counts["bfs"]+=1; counts["checks"]+=3
    for m,k,n in product(range(1,5),repeat=3):
        for _ in range(4):
            a=tuple(float(rng.randint(-4,4)) for _ in range(m*k))
            b=tuple(float(rng.randint(-4,4)) for _ in range(k*n))
            d=D(("dense",(m,n,k)),"c","f64",m*n,(0,n,1,0),
                ("mul",L("a",0,k,0,1),L("b",0,0,1,n)))
            c=call(d,{"a":Field("f64",a),"b":Field("f64",b)})["c"].values
            expect=tuple(sum(a[i*k+t]*b[t*n+j] for t in range(k)) for i in range(m) for j in range(n))
            assert c==expect
            counts["gemm"]+=1; counts["checks"]+=m*n
    for n in range(1,17):
        for _ in range(4):
            initial=tuple(rng.uniform(-2,2) for _ in range(n))
            weights=tuple(1.0/(min(n-1,i+1)-max(0,i-1)+1) for i in range(n))
            v={"x":Field("f64",initial),"w":Field("f64",weights)}
            expect=initial
            d=D(("affine",n,(-1,0,1)),"x","f64",n,(0,1,0),
                ("mul",L("x",0,0,1),L("w",0,1,0)))
            for _ in range(5):
                v=call(d,v)
                expect=tuple(sum(expect[max(0,i-1):min(n,i+2)])/len(expect[max(0,i-1):min(n,i+2)]) for i in range(n))
                assert all(isclose(a,b,abs_tol=1e-12,rel_tol=0) for a,b in zip(v["x"].values,expect))
                counts["checks"]+=n
            counts["stencil"]+=1
    for n in range(1,17):
        rows=[[j for j in range(n) if j!=i] for i in range(n)]
        dom=csr(rows);topology+=len(dom[2])+len(dom[3])
        d=D(dom,"f","f64",n,(0,1,0),("mul",("lit","f64",0.25),("sub",L("x",0,0,1),L("x",0,1,0))))
        for _ in range(4):
            x=tuple(rng.uniform(-2,2) for _ in range(n))
            f=call(d,{"x":Field("f64",x)})["f"].values
            expect=[0.0]*n
            for i in range(n):
                for j in range(i+1,n):
                    force=(x[j]-x[i])/4
                    expect[i]+=force;expect[j]-=force
            assert all(isclose(a,b,abs_tol=1e-12,rel_tol=0) for a,b in zip(f,expect))
            assert abs(sum(f))<=1e-12
            counts["pair_force"]+=1;counts["checks"]+=n+1
    f={"x":Field("u32",(3,4))}
    assert call(D(("dense",(2,)),"x","u32",2,(0,1),("add",L("x",0,1),("lit","u32",1))),f)["x"].values==(4,5)
    assert f["x"].values==(3,4)
    assert call(D(csr([[1,1],[]]),"x","u32",2,(0,1,0),L("x",0,0,1)),f)["x"].values==(8,0)
    assert call(D(("dense",(0,)),"z","u32",2,(0,1),("lit","u32",1)),f)["z"].values==(0,0)
    counts["extra"]=3
    def bad(d,fields=f):
        before=dict(fields)
        try: execute(d,fields)
        except ValueError: pass
        else: raise AssertionError("invalid descriptor accepted")
        assert fields==before
        counts["negative"]+=1
    dom=("dense",(2,))
    def base(e,dom=dom,index=(0,1),kind="u32"):
        return D(dom,"z",kind,2,index,e)
    bad(base(("unknown",)))
    bad(base(("lit","u32",1),("unknown",)))
    bad(base(("lit","u32",1),("csr",2,(0,2,1),(0,))))
    bad(base(("lit","f64",float("inf")),kind="f64"))
    bad(base(L("x",3,1)))
    bad(base(("add",L("x",0,1),("lit","f64",1.0))))
    bad(base(("add",("lit","u32",2**32-1),("lit","u32",1))))
    bad(base(("lit","u32",1),("dense",(1000,1000)),(0,0,0)))
    deep=("lit","bool",True)
    for _ in range(17): deep=("not",deep)
    bad(D(dom,"z","bool",2,(0,1),deep,"or"))
    bad(base(("lit","u32",1),index=(0,1,1)))
    bad(base(("lit","u32",1),index=(0,2)))
    return {"protocol":"X04","counts":counts,"operations":ops,"csr_construction_cells":topology,
            "seed":20261206,"limits":"Four bounded kernel families, not four validated application categories. Host builds descriptors and drives loops; no hidden callbacks. No timing or hardware claim. Index bounds checked on visited tuples; unused maps need not refer to an existing element."}
if __name__=="__main__": print(json.dumps(run(),indent=2))
