"""URF0: bounded, deterministic descriptor interpreter; standard library only."""
from dataclasses import dataclass
from itertools import product
from math import isfinite, prod

CAP=100_000
TYPES=("bool","u32","f64")

def require(ok, msg):
    if not ok: raise ValueError(msg)

def check_value(t,v):
    require(t in TYPES,"unknown type")
    ok=(type(v) is bool if t=="bool" else
        type(v) is int and 0<=v<2**32 if t=="u32" else
        type(v) is float and isfinite(v))
    require(ok,"invalid scalar or overflow")
    return v

def natural(x):
    return type(x) is int and 0<=x<=CAP

@dataclass(frozen=True)
class Field:
    kind:str
    values:tuple
    def __post_init__(self):
        require(self.kind in TYPES and type(self.values) is tuple and len(self.values)<=CAP,"field")
        for v in self.values: check_value(self.kind,v)

def domain(desc):
    require(type(desc) is tuple and bool(desc),"domain")
    tag,*a=desc
    if tag=="dense":
        require(len(a)==1 and type(a[0]) is tuple,"dense shape")
        shape=a[0]
        require(1<=len(shape)<=4 and all(natural(x) for x in shape) and prod(shape)<=CAP,"dense bound")
        return len(shape),product(*(range(n) for n in shape))
    if tag=="csr":
        require(len(a)==3,"csr arity")
        rows,offsets,cols=a
        require(natural(rows) and type(offsets) is tuple and type(cols) is tuple,"csr types")
        require(len(offsets)==rows+1 and len(cols)<=CAP and all(natural(x) for x in offsets)
                and offsets[0]==0 and offsets[-1]==len(cols)
                and all(x<=y for x,y in zip(offsets,offsets[1:]))
                and all(natural(x) for x in cols),"csr offsets")
        return 2,((i,cols[j]) for i in range(rows) for j in range(offsets[i],offsets[i+1]))
    if tag=="affine":
        require(len(a)==2,"affine arity")
        n,offsets=a
        require(natural(n) and type(offsets) is tuple and len(offsets)<=CAP
                and all(type(x) is int and abs(x)<=CAP for x in offsets)
                and n*len(offsets)<=CAP,"affine bound")
        return 2,((i,i+d) for i in range(n) for d in offsets if 0<=i+d<n)
    raise ValueError("unknown domain")

def index_check(idx,arity):
    require(type(idx) is tuple and len(idx)==arity+1
            and all(type(x) is int and abs(x)<=CAP for x in idx),"index map")

def at(idx,tup,size):
    i=idx[0]+sum(c*x for c,x in zip(idx[1:],tup))
    require(0<=i<size,"index out of range")
    return i

def infer(e,fields,arity,depth=1,budget=None):
    if budget is None: budget=[0]
    budget[0]+=1
    require(depth<=16 and budget[0]<=64 and type(e) is tuple and bool(e),"expression limit")
    op,*args=e
    if op=="lit":
        require(len(args)==2,"literal")
        check_value(*args)
        return args[0]
    if op=="load":
        require(len(args)==2 and type(args[0]) is str and args[0] in fields,"load")
        index_check(args[1],arity)
        return fields[args[0]].kind
    if op=="not":
        require(len(args)==1,"not arity")
        require(infer(args[0],fields,arity,depth+1,budget)=="bool","not type")
        return "bool"
    require(op in ("add","sub","mul","and","or","eq","lt") and len(args)==2,"unknown op")
    l,r=(infer(x,fields,arity,depth+1,budget) for x in args)
    require(l==r,"operand mismatch")
    if op in ("and","or"): require(l=="bool","boolean type")
    if op in ("add","sub","mul","lt"): require(l!="bool","numeric type")
    return "bool" if op in ("eq","lt") else l

def evaluate(e,fields,tup,counts):
    op,*args=e
    if op=="lit": return args[1]
    if op=="load":
        f=fields[args[0]]
        counts["loads"]+=1
        return f.values[at(args[1],tup,len(f.values))]
    counts["primitive_ops"]+=1
    if op=="not": return not evaluate(args[0],fields,tup,counts)
    a,b=(evaluate(x,fields,tup,counts) for x in args)
    if op=="and": return a and b
    if op=="or": return a or b
    if op=="eq": return a==b
    if op=="lt": return a<b
    v=a+b if op=="add" else a-b if op=="sub" else a*b
    return check_value("u32" if type(a) is int else "f64",v)

@dataclass(frozen=True)
class Descriptor:
    domain:tuple
    output:str
    kind:str
    size:int
    index:tuple
    expr:tuple
    reducer:str

def execute(d,fields):
    require(type(d) is Descriptor and type(fields) is dict and all(
        type(k) is str and type(v) is Field for k,v in fields.items()),"descriptor or fields")
    require(sum(len(v.values) for v in fields.values())<=CAP,"total input bound")
    require(type(d.output) is str and bool(d.output) and natural(d.size) and d.kind in TYPES,"output")
    require(d.reducer=="or" if d.kind=="bool" else d.reducer=="sum","reducer")
    arity,tuples=domain(d.domain)
    index_check(d.index,arity)
    require(infer(d.expr,fields,arity)==d.kind,"output type")
    zero={"bool":False,"u32":0,"f64":0.0}[d.kind]
    out=[zero]*d.size
    counts=dict(tuples=0,loads=0,primitive_ops=0,reductions=0,output_writes=0)
    for tup in tuples:
        counts["tuples"]+=1
        require(counts["tuples"]<=CAP,"tuple cap")
        i=at(d.index,tup,d.size)
        v=evaluate(d.expr,fields,tup,counts)
        out[i]=out[i] or v if d.reducer=="or" else check_value(d.kind,out[i]+v)
        counts["reductions"]+=1
    result=dict(fields)
    result[d.output]=Field(d.kind,tuple(out))
    counts["output_writes"]=d.size
    return result,counts
