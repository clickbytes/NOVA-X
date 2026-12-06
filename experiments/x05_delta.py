"""X05: exact incremental reachability and additive DAG propagation."""
from itertools import product
from heapq import heappush, heappop
from time import perf_counter_ns
from statistics import median
import json

def require(ok):
    if not ok: raise ValueError("invalid input")

def add(c,k,v=1): c[k]=c.get(k,0)+v

def bfs(adj,s,c):
    seen={s}; stack=[s]
    while stack:
        u=stack.pop();add(c,"visits")
        for v in adj[u]:
            add(c,"edge_scans")
            if v not in seen: seen.add(v);stack.append(v)
    return seen

def floyd(adj):
    n=len(adj);r=[[i==j or j in adj[i] for j in range(n)] for i in range(n)]
    for k in range(n):
        for i in range(n):
            for j in range(n): r[i][j]=r[i][j] or (r[i][k] and r[k][j])
    return [set(j for j in range(n) if row[j]) for row in r]

class Graph:
    def __init__(self,adj,mode):
        n=len(adj);require(n>0 and all(type(j) is int and 0<=j<n for row in adj for j in row))
        self.adj=[set(row) for row in adj]; self.mode=mode;self.setup={}
        self.rows=[bfs(self.adj,i,self.setup) for i in range(n)]
        self.rev=[set() for _ in adj] if mode=="delta" else None
        if self.rev is not None:
            for i,row in enumerate(self.rows):
                for j in row:self.rev[j].add(i);add(self.setup,"index_memberships")
        self.count={}
    def update(self,u,v,present):
        n=len(self.adj);require(type(u) is int and type(v) is int and 0<=u<n and 0<=v<n and type(present) is bool)
        c=self.count
        if (v in self.adj[u])==present:add(c,"noops");return
        if self.mode=="delta":
            affected=sorted(self.rev[u]);add(c,"index_reads",len(affected))
        elif self.mode=="affected":
            affected=[i for i,row in enumerate(self.rows) if u in row];add(c,"index_reads",n)
        else:affected=range(n)
        if present:self.adj[u].add(v)
        else:self.adj[u].remove(v)
        for i in affected:
            add(c,"affected_sources")
            old=self.rows[i];new=bfs(self.adj,i,c)
            if self.rev is not None:
                for j in old-new:self.rev[j].remove(i);add(c,"index_changes")
                for j in new-old:self.rev[j].add(i);add(c,"index_changes")
                add(c,"index_diff_inputs",len(old)+len(new))
            self.rows[i]=new
    def storage(self):
        return sum(map(len,self.rows))+ (sum(map(len,self.rev)) if self.rev is not None else 0)

def dag_values(pred,inputs):
    result=[]
    for i,row in enumerate(pred):result.append(inputs[i]+sum(result[j] for j in row))
    return result

class Event:
    def __init__(self,pred,inputs,mode):
        n=len(pred)
        require(n>0 and len(inputs)==n and all(type(x) is int for x in inputs)
                and all(type(j) is int and 0<=j<i for i,row in enumerate(pred) for j in row))
        self.pred=[tuple(row) for row in pred];self.inputs=list(inputs);self.mode=mode
        self.values=dag_values(self.pred,self.inputs);self.count={}
        self.succ=[[] for _ in pred] if mode!="full" else None
        if self.succ is not None:
            for i,row in enumerate(pred):
                for j in row:self.succ[j].append(i)
        self.setup={"nodes":n,"incoming":sum(map(len,pred)),"reverse_entries":sum(map(len,self.succ)) if self.succ is not None else 0}
    def update(self,i,v):
        require(type(i) is int and 0<=i<len(self.pred) and type(v) is int)
        delta=v-self.inputs[i];self.inputs[i]=v;c=self.count
        if not delta:add(c,"noops");return
        if self.mode=="full":
            self.values=dag_values(self.pred,self.inputs);add(c,"nodes",len(self.pred));add(c,"incoming",sum(map(len,self.pred)));return
        if self.mode=="arithmetic":
            # Independent additive baseline: forward topological scan of accumulated deltas.
            changes={i:delta}
            for j in range(i,len(self.pred)):
                add(c,"scan_nodes")
                d=changes.get(j,0)
                if d:
                    self.values[j]+=d;add(c,"nodes")
                    for k in self.succ[j]:changes[k]=changes.get(k,0)+d;add(c,"propagation_edges")
            return
        heap=[i];pending={i};add(c,"queue_insertions")
        while heap:
            j=heappop(heap);pending.remove(j);add(c,"nodes")
            new=self.inputs[j]+sum(self.values[k] for k in self.pred[j]);add(c,"incoming",len(self.pred[j]))
            if new!=self.values[j]:
                self.values[j]=new
                for k in self.succ[j]:
                    add(c,"propagation_edges")
                    if k not in pending:pending.add(k);heappush(heap,k);add(c,"queue_insertions")

def verify_graph(g,expected):
    assert g.rows==expected
    if g.rev is not None:
        assert all(g.rev[j]=={i for i,row in enumerate(expected) if j in row} for j in range(len(expected)))

def graph_cases():
    cases=cells=0
    for bits in range(512):
        adj=[{j for j in range(3) if bits&(1<<(3*i+j))} for i in range(3)]
        old=floyd(adj)
        for u,v,p in product(range(3),range(3),(False,True)):
            updated=[set(row) for row in adj]
            (updated[u].add if p else updated[u].discard)(v)
            expected=floyd(updated)
            for mode in ("full","affected","delta"):
                g=Graph(adj,mode);verify_graph(g,old);g.update(u,v,p);verify_graph(g,expected)
            cases+=1;cells+=9
    return cases,cells

def event_cases():
    edges=[(j,i) for i in range(4) for j in range(i)]
    cases=0
    for bits in range(64):
        pred=[tuple(j for k,(j,t) in enumerate(edges) if t==i and bits&(1<<k)) for i in range(4)]
        for inputs in product((0,1),repeat=4):
            for i,v in product(range(4),(0,1)):
                updated=list(inputs);updated[i]=v;expected=dag_values(pred,updated)
                for mode in ("full","arithmetic","delta"):
                    e=Event(pred,inputs,mode);e.update(i,v);assert e.values==expected
                cases+=1
    return cases

def graph_topology(kind,n=128):
    return [({i+1} if i+1<n and (kind!="local" or (i+1)%16) else
             {0} if kind=="cycle" and i==n-1 else set()) for i in range(n)]

def timed(factory,modes,updates,check,storage):
    data={m:{"setup_ns":[],"updates_ns":[]} for m in modes}
    for rep in range(5):
        for m in modes[rep%len(modes):]+modes[:rep%len(modes)]:
            t=perf_counter_ns();obj=factory(m);data[m]["setup_ns"].append(perf_counter_ns()-t)
            t=perf_counter_ns()
            for u in updates:obj.update(*u)
            data[m]["updates_ns"].append(perf_counter_ns()-t)
            check(obj,len(updates))
            data[m].update(setup_counts=obj.setup,update_counts=obj.count,storage_entries=storage(obj))
    for m in modes:
        obj=factory(m)
        for k,u in enumerate(updates,1):obj.update(*u);check(obj,k)
        d=data[m];d["median_setup_ns"]=median(d["setup_ns"]);d["median_updates_ns"]=median(d["updates_ns"])
    for m in modes[1:]:
        d=data[m];full=data[modes[0]]
        saved=(full["median_updates_ns"]-d["median_updates_ns"])/len(updates)
        extra=d["median_setup_ns"]-full["median_setup_ns"]
        d["break_even_updates_vs_full"]=max(0,__import__("math").ceil(extra/saved)) if saved>0 else None
    return data

def run():
    gc,cells=graph_cases();ec=event_cases()
    graph={};event={}
    for kind in ("local","chain","cycle"):
        adj=graph_topology(kind);updates=[(7,8,bool(i%2)) for i in range(64)]
        # Separate reference execution, outside the timed regions.
        ref=Graph(adj,"full");expected=[]
        for u in updates:ref.update(*u);expected.append([set(row) for row in ref.rows])
        graph[kind]=timed(lambda m:Graph(adj,m),("full","affected","delta"),updates,
                          lambda g,k:verify_graph(g,expected[k-1]),lambda g:g.storage())
    for kind in ("local","chain","star"):
        pred=[tuple([0]) if kind=="star" and i else
              tuple([i-1]) if i and kind!="star" and (kind!="local" or i%16) else () for i in range(128)]
        inputs=[0]*128;updates=[(0,1-i%2) for i in range(64)]
        expected=[]
        for i,v in updates:inputs[i]=v;expected.append(dag_values(pred,inputs))
        def check(e,k):assert e.values==expected[k-1]
        event[kind]=timed(lambda m:Event(pred,[0]*128,m),("full","arithmetic","delta"),updates,check,
                          lambda e:sum(map(len,e.pred))+(sum(map(len,e.succ)) if e.succ is not None else 0)+2*len(e.pred))
    negative=0
    for fn in (lambda:Graph([{1}],"delta"),lambda:Graph([set()],"delta").update(0,1,True),
               lambda:Event([(0,)],[0],"delta"),lambda:Event([()],[False],"delta"),
               lambda:Event([()],[0],"delta").update(0,True)):
        try:fn()
        except ValueError:negative+=1
        else:raise AssertionError("invalid input accepted")
    # Explicit fan-in and no-op controls.
    for mode in ("full","arithmetic","delta"):
        e=Event([(),(0,),(0,),(1,2)],[0]*4,mode);e.update(0,1);assert e.values==[1,1,1,2]
        e.update(0,1);assert e.values==[1,1,1,2]
    return {"protocol":"X05","graph_cases":gc,"graph_cells":cells,"event_cases":ec,
            "negative_rejected":negative,"graph":graph,"event":event,
            "limits":"Python timings descriptive; full and affected BFS and additive DAG baselines only. Candidate is not integrated into URF. Logical entries exclude Python overhead and shared graph adjacency."}
if __name__=="__main__":print(json.dumps(run(),indent=2))
