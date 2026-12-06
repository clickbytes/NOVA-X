#define _POSIX_C_SOURCE 200809L
#include "rel_vm.h"

#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define BUILDER_CAP 1024u
#define CAMPAIGN_SEED UINT64_C(20261206)
#define RUN_BUDGET UINT64_C(128)
#define INS(op_,a_,b_,c_) ((RelInstruction){(op_),(a_),(b_),(c_)})

typedef struct { RelInstruction code[BUILDER_CAP]; uint32_t count; } Builder;
typedef struct {
    uint64_t comparisons, opcode[7], branches_taken, branches_not_taken;
    uint64_t terminal_halted, terminal_exhausted, terminal_failed;
    uint64_t error_counts[6];
    uint64_t divergences;
    uint32_t first_divergence_program_size;
    uint32_t first_divergence_pc;
    char first_divergence_field[32];
} CampaignStats;

static int failures;
static void check(int ok, const char *what) {
    if (!ok) { fprintf(stderr, "FAIL: %s\n", what); failures++; }
}
static void emit(Builder *b, RelInstruction i) {
    if (b->count >= BUILDER_CAP) { fprintf(stderr, "program builder overflow\n"); exit(2); }
    b->code[b->count++] = i;
}
static void put16(uint8_t *p, uint16_t x) { p[0]=(uint8_t)x; p[1]=(uint8_t)(x>>8); }
static void put32(uint8_t *p, uint32_t x) { p[0]=(uint8_t)x; p[1]=(uint8_t)(x>>8); p[2]=(uint8_t)(x>>16); p[3]=(uint8_t)(x>>24); }
static uint8_t *encode(const RelInstruction *code, uint32_t count, size_t *length) {
    size_t n = REL_HEADER_SIZE + (size_t)count * REL_INSTRUCTION_SIZE;
    uint8_t *p = calloc(n ? n : 1, 1);
    if (!p) return NULL;
    memcpy(p, "REL1", 4); put16(p+4, REL_FORMAT_VERSION); put16(p+6, REL_HEADER_SIZE);
    put16(p+8, REL_INSTRUCTION_SIZE); put16(p+10, 0); put32(p+12, count); put32(p+16, 0);
    for (uint32_t i=0; i<count; ++i) {
        uint8_t *q=p+REL_HEADER_SIZE+(size_t)i*REL_INSTRUCTION_SIZE;
        put32(q,code[i].opcode); put32(q+4,code[i].a); put32(q+8,code[i].b); put32(q+12,code[i].c);
    }
    *length=n; return p;
}
static int load_code(const RelInstruction *code, uint32_t count, RelProgram *program, RelLoadError *error) {
    size_t length=0; uint8_t *bytes=encode(code,count,&length);
    if (!bytes) return 0;
    int ok=rel_decode(bytes,length,program,error); free(bytes); return ok;
}
static const char *status_name(uint32_t s) {
    switch(s) { case REL_RUNNING:return "RUNNING"; case REL_HALTED:return "HALTED"; case REL_EXHAUSTED:return "EXHAUSTED"; case REL_FAILED:return "FAILED"; default:return "UNKNOWN"; }
}
static int expect_program_error(RelInstruction *code, uint32_t count, uint32_t pc, const char *field) {
    RelProgram p={0}; RelLoadError e={0}; int ok=load_code(code,count,&p,&e);
    rel_program_free(&p);
    return !ok && e.instruction==pc && strcmp(e.field,field)==0;
}
static void test_loader(void) {
    RelInstruction one[2] = { INS(REL_HALT,0,0,0), INS(REL_HALT,0,0,0) };
    one[0].opcode=99; one[1].a=99;
    check(expect_program_error(one,2,0,"opcode"),"loader chooses earliest instruction error");
    RelInstruction bad=INS(REL_GET,16,0,4);
    check(expect_program_error(&bad,1,0,"a"),"loader checks fields in operand order");
    bad=INS(REL_GET,0,0,4);
    check(expect_program_error(&bad,1,0,"c"),"loader rejects invalid relation label");
    bad=INS(REL_JEQ,0,0,1);
    check(expect_program_error(&bad,1,0,"c"),"loader rejects invalid jump target");
    bad=INS(REL_NEW,0,1,0);
    check(expect_program_error(&bad,1,0,"b"),"loader rejects reserved operand");
    bad=INS(REL_HALT,1,0,0);
    check(expect_program_error(&bad,1,0,"a"),"loader validates HALT reserved fields");
    RelProgram p={0}; RelLoadError e={0}; size_t n=0; uint8_t *bytes=encode(&bad,1,&n);
    bytes[0]='X'; check(!rel_decode(bytes,n,&p,&e) && strcmp(e.field,"magic")==0,"loader rejects bad magic");
    bytes[0]='R'; check(!rel_decode(bytes,n-1,&p,&e) && strcmp(e.field,"length")==0,"loader rejects truncated bytecode");
    free(bytes);
}

typedef struct { int equal; uint64_t comparisons; RelState c, a; uint32_t mismatch_pc; char mismatch[32]; } PairRun;
static PairRun run_pair(const RelProgram *program, const RelState *initial) {
    PairRun out; memset(&out,0,sizeof(out));
    if (initial) out.c=*initial; else rel_state_init(&out.c,RUN_BUDGET);
    out.a=out.c; out.equal=1;
    const char *field=NULL;
    if (!rel_state_equal(&out.c,&out.a,&field)) { out.equal=0; snprintf(out.mismatch,sizeof(out.mismatch),"%s",field); }
    uint64_t guard=0, guard_limit=out.c.budget+4;
    while (out.c.status==REL_RUNNING && guard++ < guard_limit) {
        uint32_t pc=out.c.pc;
        (void)rel_step_c(&out.c,program);
        (void)rel_step_asm(&out.a,program);
        out.comparisons++;
        if (!rel_state_equal(&out.c,&out.a,&field)) {
            out.equal=0; out.mismatch_pc=pc; snprintf(out.mismatch,sizeof(out.mismatch),"%s",field); break;
        }
    }
    if (guard>=guard_limit && out.c.status==REL_RUNNING) { out.equal=0; snprintf(out.mismatch,sizeof(out.mismatch),"step_guard"); }
    if (out.equal && out.c.status!=REL_RUNNING) {
        RelState before_c=out.c, before_a=out.a;
        (void)rel_step_c(&out.c,program); (void)rel_step_asm(&out.a,program); out.comparisons++;
        if (!rel_state_equal(&before_c,&out.c,&field) || !rel_state_equal(&before_a,&out.a,&field) || !rel_state_equal(&out.c,&out.a,&field)) {
            out.equal=0; snprintf(out.mismatch,sizeof(out.mismatch),"terminal_idempotence");
        }
    }
    return out;
}
static int run_loaded(const RelInstruction *code, uint32_t count, const RelState *initial, PairRun *run) {
    RelProgram p={0}; RelLoadError e={0};
    if (!load_code(code,count,&p,&e)) { fprintf(stderr,"unexpected decode error at %u.%s: %s\n",e.instruction,e.field,e.reason); return 0; }
    *run=run_pair(&p,initial); rel_program_free(&p); return 1;
}
static int unchanged_except_terminal_fields(const RelState *before, const RelState *after) {
    RelState x=*before, y=*after; x.status=y.status; x.error=y.error; x.attempts=y.attempts;
    return rel_state_equal(&x,&y,NULL);
}
static void test_execution_edges(void) {
    RelInstruction code[2]={INS(REL_NEW,1,0,0),INS(REL_HALT,0,0,0)}; PairRun r;
    check(run_loaded(code,2,NULL,&r) && r.equal && r.c.status==REL_HALTED && r.c.executed==2 && r.c.entity_count==1,"NEW and HALT execute and halt explicitly");
    check(run_loaded(NULL,0,NULL,&r) && r.equal && r.c.status==REL_EXHAUSTED && r.c.executed==0,"natural program exhaustion is terminal, not success");

    code[0]=INS(REL_SET,0,0,1); RelState init; rel_state_init(&init,8); init.entity_count=1; init.regs[1]=1;
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.status==REL_FAILED && r.c.error==REL_ERR_NULL_SOURCE && r.c.pc==0 && r.c.executed==0,"SET with null source fails transactionally");
    check(unchanged_except_terminal_fields(&init,&r.c),"null-source error leaves machine data unchanged");

    code[0]=INS(REL_NEW,1,0,0); rel_state_init(&init,8); init.entity_count=REL_ENTITY_LIMIT;
    RelState before=init;
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.status==REL_FAILED && r.c.error==REL_ERR_OOM && r.c.pc==0 && r.c.executed==0,"NEW reports OOM without executing");
    check(unchanged_except_terminal_fields(&before,&r.c),"OOM leaves machine data and costs unchanged");

    code[0]=INS(REL_NEW,1,0,0); rel_state_init(&init,0);
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.status==REL_FAILED && r.c.error==REL_ERR_BUDGET && r.c.pc==0 && r.c.entity_count==0 && r.c.executed==0,"budget is checked before instruction fetch");

    code[0]=INS(REL_HALT,0,0,0); rel_state_init(&init,1); run_loaded(code,1,&init,&r);
    RelProgram p={0}; RelLoadError e={0}; load_code(code,1,&p,&e);
    RelState tc=r.c, ta=r.a;
    rel_step_c(&tc,&p); rel_step_asm(&ta,&p);
    check(rel_state_equal(&tc,&r.c,NULL) && rel_state_equal(&ta,&r.a,NULL),"repeated HALT terminal calls are idempotent");
    rel_program_free(&p);

    code[0]=INS(REL_GET,1,1,0); rel_state_init(&init,8); init.entity_count=1; init.regs[1]=1; init.relations[0][0]=1;
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.regs[1]==1 && r.c.status==REL_EXHAUSTED,"GET d,d,r reads before writing");
    code[0]=INS(REL_GET,1,1,1); init.relations[0][1]=0;
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.regs[1]==0,"missing GET relation returns R0");

    code[0]=INS(REL_SET,1,0,0); init.relations[0][0]=1;
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.relations[0][0]==0 && r.c.regs[0]==0,"SET with null target removes the relation");
    code[0]=INS(REL_COPY,0,1,0);
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.regs[0]==0,"R0 remains immutable when used as a destination");

    code[0]=INS(REL_GET,1,2,0); rel_state_init(&init,4); init.entity_count=1; init.regs[2]=9;
    check(run_loaded(code,1,&init,&r) && r.equal && r.c.status==REL_FAILED && r.c.error==REL_ERR_BAD_ENTITY && r.c.pc==0,"invalid runtime entity fails without partial writes");
}

static uint32_t chain_depth(const RelState *s, uint32_t root, uint32_t label) {
    uint32_t n=0, seen[REL_ENTITY_LIMIT+1]={0};
    while (root) {
        if (root>s->entity_count || seen[root] || n>=REL_ENTITY_LIMIT) return UINT32_MAX;
        seen[root]=1; n++; root=s->relations[root-1][label];
    }
    return n;
}
static void prepare_chain(RelState *s, uint32_t n, uint32_t reg) {
    rel_state_init(s,100); s->entity_count=n; s->regs[reg]=n;
    for (uint32_t id=2; id<=n; ++id) s->relations[id-1][0]=id-1;
}
static void test_unary(void) {
    uint64_t cases=0;
    for (uint32_t n=0;n<=15;++n) {
        Builder b={0}; emit(&b,INS(REL_NEW,2,0,0)); emit(&b,INS(REL_SET,2,0,1)); emit(&b,INS(REL_COPY,1,2,0)); emit(&b,INS(REL_HALT,0,0,0));
        RelState s; prepare_chain(&s,n,1); PairRun r;
        check(run_loaded(b.code,b.count,&s,&r) && r.equal && r.c.status==REL_HALTED && chain_depth(&r.c,r.c.regs[1],0)==n+1,"unary increment agrees with integer oracle"); cases++;
        Builder d={0}; emit(&d,INS(REL_GET,1,1,0)); emit(&d,INS(REL_HALT,0,0,0));
        check(run_loaded(d.code,d.count,&s,&r) && r.equal && r.c.status==REL_HALTED && chain_depth(&r.c,r.c.regs[1],0)==(n?n-1:0),"unary decrement agrees with saturating oracle"); cases++;
    }
    printf("unary cases: %" PRIu64 " (increment/decrement, n=0..15)\n",cases);
}

static void test_addition(void) {
    uint32_t ok=0, oom=0; uint64_t comparisons=0;
    for (uint32_t a=0;a<=15;++a) for (uint32_t b=0;b<=15;++b) {
        Builder code={0}; for (uint32_t i=0;i<b;++i) emit(&code,INS(REL_NEW,15,0,0)); emit(&code,INS(REL_HALT,0,0,0));
        RelState s; rel_state_init(&s,64); s.entity_count=a+b;
        PairRun r; int loaded=run_loaded(code.code,code.count,&s,&r); check(loaded && r.equal,"addition C/ASM trace matches");
        comparisons+=r.comparisons;
        int should= a+2*b<=REL_ENTITY_LIMIT;
        if (should) { ok++; check(r.c.status==REL_HALTED && r.c.entity_count==a+2*b,"addition result agrees with allocation oracle"); }
        else { oom++; check(r.c.status==REL_FAILED && r.c.error==REL_ERR_OOM && r.c.entity_count==REL_ENTITY_LIMIT,"addition reports explicit capacity error"); }
    }
    check(ok==207 && oom==49,"all 256 addition pairs split into 207 successes and 49 OOM cases");
    printf("addition pairs: 256; successes: %u; explicit OOM: %u; step comparisons: %" PRIu64 "\n",ok,oom,comparisons);
}

static void test_conditionals(void) {
    RelInstruction code[]={INS(REL_JEQ,1,2,3),INS(REL_NEW,3,0,0),INS(REL_HALT,0,0,0),INS(REL_COPY,3,1,0),INS(REL_HALT,0,0,0)};
    for (uint32_t equal=0;equal<2;++equal) {
        RelState s; rel_state_init(&s,16); s.entity_count=2; s.regs[1]=1; s.regs[2]=equal?1:2;
        PairRun r; check(run_loaded(code,5,&s,&r) && r.equal && r.c.status==REL_HALTED,"conditional C/ASM trace matches");
        if (equal) check(r.c.regs[3]==1 && r.c.entity_count==2,"JEQ taken branch matches oracle");
        else check(r.c.regs[3]==3 && r.c.entity_count==3,"JEQ fall-through matches oracle");
    }
}

typedef struct { uint8_t op; uint8_t counter; uint32_t zero, nonzero, next; } Cm2Insn;
static const Cm2Insn cm2[]={{1,1,0,0,1},{1,2,0,0,2},{2,1,4,3,0},{2,2,4,3,0},{3,0,0,0,0}};
static int compile_cm2(Builder *b,uint32_t entry[5]) {
    uint32_t zero_fix[5], nz_fix[5], next_fix[5]; memset(zero_fix,0xff,sizeof(zero_fix)); memset(nz_fix,0xff,sizeof(nz_fix)); memset(next_fix,0xff,sizeof(next_fix));
    for (uint32_t pc=0;pc<5;++pc) {
        entry[pc]=b->count;
        if (cm2[pc].op==1) {
            emit(b,INS(REL_NEW,3,0,0)); emit(b,INS(REL_SET,3,0,cm2[pc].counter)); emit(b,INS(REL_COPY,cm2[pc].counter,3,0));
            next_fix[pc]=b->count; emit(b,INS(REL_JEQ,0,0,0));
        } else if (cm2[pc].op==2) {
            zero_fix[pc]=b->count; emit(b,INS(REL_JEQ,cm2[pc].counter,0,0));
            emit(b,INS(REL_GET,3,cm2[pc].counter,0)); emit(b,INS(REL_COPY,cm2[pc].counter,3,0));
            nz_fix[pc]=b->count; emit(b,INS(REL_JEQ,0,0,0));
        } else emit(b,INS(REL_HALT,0,0,0));
    }
    for (uint32_t pc=0;pc<5;++pc) {
        if (next_fix[pc]!=UINT32_MAX) b->code[next_fix[pc]].c=entry[cm2[pc].next];
        if (zero_fix[pc]!=UINT32_MAX) b->code[zero_fix[pc]].c=entry[cm2[pc].zero];
        if (nz_fix[pc]!=UINT32_MAX) b->code[nz_fix[pc]].c=entry[cm2[pc].nonzero];
    }
    return (int)b->count;
}
static void test_cm2(void) {
    uint32_t entry[5]; Builder b={0}; compile_cm2(&b,entry);
    for (uint32_t initial1=0;initial1<=3;++initial1) for (uint32_t initial2=0;initial2<=3;++initial2) {
        RelState s; rel_state_init(&s,100);s.entity_count=initial1+initial2;s.regs[1]=initial1;s.regs[2]=initial2?initial1+initial2:0;
        for(uint32_t id=2;id<=initial1;++id)s.relations[id-1][0]=id-1;
        for(uint32_t id=initial1+2;id<=initial1+initial2;++id)s.relations[id-1][0]=id-1;
        PairRun pair; RelProgram p={0}; RelLoadError e={0};
        check(load_code(b.code,b.count,&p,&e),"CM2 translation bytecode validates");
        RelState c=s,a=s; uint32_t ref_pc=0,ref_count[2]={initial1,initial2}, ref_halt=0; uint32_t guard=0;
        while (c.status==REL_RUNNING && guard++<80) {
            (void)rel_step_c(&c,&p); (void)rel_step_asm(&a,&p);
            const char *field=NULL; check(rel_state_equal(&c,&a,&field),"CM2 translated C/ASM states match");
            int boundary=-1; for (int k=0;k<5;++k) if (c.status==REL_RUNNING && c.pc==entry[k]) boundary=k;
            if (boundary>=0) {
                const Cm2Insn *ins=&cm2[ref_pc];
                if (ins->op==1) { ref_count[ins->counter-1]++; ref_pc=ins->next; }
                else if (ins->op==2) { if (ref_count[ins->counter-1]==0) ref_pc=ins->zero; else { ref_count[ins->counter-1]--; ref_pc=ins->nonzero; } }
                check((uint32_t)boundary==ref_pc && chain_depth(&c,c.regs[1],0)==ref_count[0] && chain_depth(&c,c.regs[2],0)==ref_count[1],"CM2 configuration matches direct interpreter at boundary");
            } else if (c.status==REL_HALTED) {
                ref_halt=1; check(ref_pc==4,"CM2 direct interpreter reaches halt instruction");
            }
        }
        check(c.status==REL_HALTED && a.status==REL_HALTED && ref_halt,"translated CM2 and direct oracle both halt");
        (void)pair; rel_program_free(&p);
    }
    printf("CM2 cases: 16 initial counter pairs; translated configuration and halt checked\n");
}

static int oracle_reachable(const uint8_t adj[3][3],uint32_t from,uint32_t to) {
    uint8_t seen[3]={0}; uint32_t q[3],head=0,tail=0; q[tail++]=from; seen[from]=1;
    while(head<tail) { uint32_t u=q[head++]; if(u==to)return 1; for(uint32_t v=0;v<3;++v) if(adj[u][v]&&!seen[v]){seen[v]=1;q[tail++]=v;} }
    return 0;
}
static void build_graph_query(Builder *b,const uint8_t adj[3][3],uint32_t from,uint32_t to) {
    for(uint32_t v=0;v<3;++v) emit(b,INS(REL_NEW,v+1,0,0));
    for(uint32_t u=0;u<3;++u) for(uint32_t v=0;v<3;++v) if(adj[u][v]) emit(b,INS(REL_SET,u+1,v,v+1));
    uint32_t fix[48], nfix=0;
    for(uint32_t len=0;len<=3;++len) {
        uint32_t paths=1; for(uint32_t i=0;i<len;++i) paths*=3;
        for(uint32_t code=0;code<paths;++code) {
            uint32_t digits[3]={0},x=code; for(uint32_t i=0;i<len;++i){digits[i]=x%3;x/=3;}
            emit(b,INS(REL_COPY,4,from+1,0)); uint32_t curr=4;
            for(uint32_t i=0;i<len;++i){uint32_t dest=5+i;emit(b,INS(REL_GET,dest,curr,digits[i]));curr=dest;}
            fix[nfix++]=b->count; emit(b,INS(REL_JEQ,curr,to+1,0));
        }
    }
    emit(b,INS(REL_HALT,0,0,0)); /* fall-through result: unreachable */
    uint32_t hit=b->count; emit(b,INS(REL_HALT,0,0,0)); /* jumped-to result: reachable */
    for(uint32_t i=0;i<nfix;++i)b->code[fix[i]].c=hit;
}
static void test_graphs(void) {
    uint32_t queries=0, reachable=0; uint64_t comparisons=0;
    for(uint32_t mask=0;mask<512;++mask) {
        uint8_t adj[3][3]; for(uint32_t u=0;u<3;++u)for(uint32_t v=0;v<3;++v)adj[u][v]=(uint8_t)((mask>>(u*3+v))&1u);
        for(uint32_t s=0;s<3;++s)for(uint32_t t=0;t<3;++t) {
            Builder b={0}; build_graph_query(&b,adj,s,t); PairRun r; RelState initial; rel_state_init(&initial,512);
            check(run_loaded(b.code,b.count,&initial,&r) && r.equal,"graph query C/ASM traces agree"); comparisons+=r.comparisons;
            int expected=oracle_reachable((const uint8_t (*)[3])adj,s,t); reachable+=(uint32_t)expected;
            uint32_t hit_pc=b.count-1;
            check(r.c.status==REL_HALTED && ((r.c.pc==hit_pc+1)==expected),"graph reachability agrees with independent BFS oracle");
            queries++;
        }
    }
    check(queries==4608,"all 4,608 directed three-vertex graph queries ran");
    printf("directed graph queries: %u; reachable: %u; state comparisons: %" PRIu64 "\n",queries,reachable,comparisons);
}

static uint64_t splitmix64(uint64_t *x) {
    uint64_t z=(*x+=UINT64_C(0x9E3779B97F4A7C15));
    z=(z^(z>>30))*UINT64_C(0xBF58476D1CE4E5B9); z=(z^(z>>27))*UINT64_C(0x94D049BB133111EB); return z^(z>>31);
}
static void generate_program(Builder *b,uint64_t *rng,uint32_t *coverage) {
    memset(b,0,sizeof(*b)); uint32_t n=1u+(uint32_t)(splitmix64(rng)%24u);
    for(uint32_t i=0;i<n;++i) {
        uint32_t op=1u+(uint32_t)(splitmix64(rng)%6u),a=(uint32_t)(splitmix64(rng)%16u),d=(uint32_t)(splitmix64(rng)%16u),x=(uint32_t)(splitmix64(rng));
        switch(op) {
        case REL_NEW: emit(b,INS(op,a,0,0)); break;
        case REL_GET: emit(b,INS(op,a,d,x%REL_LABEL_COUNT)); break;
        case REL_SET: emit(b,INS(op,a,x%REL_LABEL_COUNT,d)); break;
        case REL_COPY: emit(b,INS(op,a,d,0)); break;
        case REL_JEQ: emit(b,INS(op,a,d,x%n)); break;
        default: emit(b,INS(op,0,0,0)); break;
        }
        coverage[op]++;
    }
}
static void campaign(uint32_t n,CampaignStats *stats) {
    uint64_t rng=CAMPAIGN_SEED;
    for(uint32_t i=0;i<n;++i) {
        Builder b={0}; uint32_t generated[7]={0}; generate_program(&b,&rng,generated);
        RelProgram p={0}; RelLoadError e={0};
        if(!load_code(b.code,b.count,&p,&e)) { fprintf(stderr,"generated invalid bytecode at program %u: %s\n",i,e.reason); failures++; continue; }
        RelState c,a; rel_state_init(&c,RUN_BUDGET); a=c;
        uint32_t guard=0;
        while(c.status==REL_RUNNING && guard++<RUN_BUDGET+2) {
            uint32_t pc=c.pc; int has_instruction=pc<p.count; RelInstruction in={0}; int branch_equal=0;
            if(has_instruction) in=p.code[pc];
            if(has_instruction && in.opcode==REL_JEQ) branch_equal=(c.regs[in.a]==c.regs[in.b]);
            (void)rel_step_c(&c,&p); (void)rel_step_asm(&a,&p); stats->comparisons++;
            if(has_instruction && in.opcode<7)stats->opcode[in.opcode]++;
            if(has_instruction && in.opcode==REL_JEQ) { if(branch_equal)stats->branches_taken++; else stats->branches_not_taken++; }
            const char *field=NULL;
            if(!rel_state_equal(&c,&a,&field)) {
                stats->divergences++;
                if(!stats->first_divergence_field[0]) { stats->first_divergence_program_size=b.count;stats->first_divergence_pc=pc;snprintf(stats->first_divergence_field,sizeof(stats->first_divergence_field),"%s",field?field:"unknown"); }
                break;
            }
        }
        if(c.status==REL_HALTED)stats->terminal_halted++;
        else if(c.status==REL_EXHAUSTED)stats->terminal_exhausted++;
        else if(c.status==REL_FAILED) { stats->terminal_failed++; if(c.error<6)stats->error_counts[c.error]++; }
        if(c.status!=REL_RUNNING) {
            RelState before_c=c,before_a=a; (void)rel_step_c(&c,&p);(void)rel_step_asm(&a,&p);stats->comparisons++;
            if(!rel_state_equal(&before_c,&c,NULL)||!rel_state_equal(&before_a,&a,NULL)||!rel_state_equal(&c,&a,NULL))stats->divergences++;
        }
        rel_program_free(&p);
    }
}

static void json_state(FILE *f,const RelState *s) {
    fprintf(f,"{\"pc\":%u,\"status\":\"%s\",\"error\":%u,\"attempts\":%" PRIu64 ",\"executed\":%" PRIu64 ",\"budget\":%" PRIu64 ",\"cost_steps\":%" PRIu64 ",\"searches\":%" PRIu64 ",\"allocations\":%" PRIu64 ",\"relation_writes\":%" PRIu64 ",\"entity_count\":%u,\"registers\":[",s->pc,status_name(s->status),s->error,s->attempts,s->executed,s->budget,s->cost_steps,s->searches,s->allocations,s->relation_writes,s->entity_count);
    for(uint32_t i=0;i<REL_REGISTER_COUNT;++i)fprintf(f,"%s%u",i?",":"",s->regs[i]);
    fprintf(f,"],\"relations\":["); int first=1;
    for(uint32_t i=0;i<REL_ENTITY_LIMIT;++i)for(uint32_t j=0;j<REL_LABEL_COUNT;++j)if(s->relations[i][j]){fprintf(f,"%s[%u,%u,%u]",first?"":",",i+1,j,s->relations[i][j]);first=0;}
    fprintf(f,"]}");
}
static int write_trace(const char *path) {
    RelInstruction code[]={INS(REL_NEW,1,0,0),INS(REL_NEW,2,0,0),INS(REL_SET,1,0,2),INS(REL_GET,3,1,0),INS(REL_COPY,3,3,0),INS(REL_JEQ,2,3,7),INS(REL_HALT,0,0,0),INS(REL_HALT,0,0,0)};
    RelProgram p={0};RelLoadError e={0};if(!load_code(code,8,&p,&e))return 0;
    FILE*f=fopen(path,"w");if(!f){perror(path);rel_program_free(&p);return 0;}
    fprintf(f,"{\"format\":\"nova-rel-trace/1\",\"note\":\"This file is an execution trace; the viewer does not execute REL.\",\"steps\":[");
    RelState c,a;rel_state_init(&c,64);a=c;int first=1;
    while(c.status==REL_RUNNING){rel_step_c(&c,&p);rel_step_asm(&a,&p);if(!first)fputc(',',f);first=0;fprintf(f,"{\"c\":");json_state(f,&c);fprintf(f,",\"asm\":");json_state(f,&a);fprintf(f,"}");}
    fprintf(f,"]}\n");fclose(f);rel_program_free(&p);return 1;
}
static int write_campaign_json(const char *path,uint32_t n,const CampaignStats*s) {
    FILE*f=fopen(path,"w");if(!f){perror(path);return 0;}
    fprintf(f,"{\n  \"format\": \"nova-rel-campaign/1\",\n  \"date\": \"2026-12-06\",\n  \"generator\": \"SplitMix64 (Steele et al. constants; implementation in native/harness.c)\",\n  \"seed\": \"20261206\",\n  \"programs\": %u,\n  \"step_state_comparisons\": %" PRIu64 ",\n  \"opcode_execution_counts\": {\"NEW\":%" PRIu64 ",\"GET\":%" PRIu64 ",\"SET\":%" PRIu64 ",\"COPY\":%" PRIu64 ",\"JEQ\":%" PRIu64 ",\"HALT\":%" PRIu64 "},\n  \"jump_taken\": %" PRIu64 ",\n  \"jump_not_taken\": %" PRIu64 ",\n  \"terminal\": {\"halted\":%" PRIu64 ",\"exhausted\":%" PRIu64 ",\"failed\":%" PRIu64 "},\n  \"errors\": {\"budget\":%" PRIu64 ",\"oom\":%" PRIu64 ",\"null_source\":%" PRIu64 ",\"bad_entity\":%" PRIu64 ",\"bad_opcode\":%" PRIu64 "},\n  \"divergences\": %" PRIu64 ",\n  \"smallest_counterexample\": null\n}\n",n,s->comparisons,s->opcode[1],s->opcode[2],s->opcode[3],s->opcode[4],s->opcode[5],s->opcode[6],s->branches_taken,s->branches_not_taken,s->terminal_halted,s->terminal_exhausted,s->terminal_failed,s->error_counts[1],s->error_counts[2],s->error_counts[3],s->error_counts[4],s->error_counts[5],s->divergences);
    fclose(f);return 1;
}

typedef struct {
    uint64_t total_ns, construction_ns, loading_ns, decoding_ns, initialization_ns;
    uint64_t c_execution_ns, asm_execution_ns, verification_ns;
    uint64_t programs, program_bytes, native_program_bytes, state_bytes, entity_slots_used, entity_slots_free;
    uint64_t relation_slots_used, relation_slots_free, searches, allocations, unreachable;
    uint64_t entity_byte_ratio_milli, relation_byte_ratio_milli;
    uint64_t entity_ratio_cases, relation_ratio_cases;
} PerfSample;
typedef struct { const char *name; uint32_t cases; } PerfWorkload;
static const PerfWorkload perf_workloads[]={
    {"unary",32},{"addition",256},{"conditionals",2},{"cm2",16},{"graph_reachability",4608}
};
static uint64_t now_ns(void) { struct timespec t; if(clock_gettime(CLOCK_MONOTONIC,&t)!=0)return 0; return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec; }
static uint32_t unreachable_count(const RelState *s) {
    uint8_t seen[REL_ENTITY_LIMIT+1]={0}; uint32_t q[REL_ENTITY_LIMIT],head=0,tail=0;
    for(uint32_t r=0;r<REL_REGISTER_COUNT;++r) { uint32_t id=s->regs[r]; if(id && id<=s->entity_count&&!seen[id]){seen[id]=1;q[tail++]=id;} }
    while(head<tail) { uint32_t id=q[head++]; for(uint32_t l=0;l<REL_LABEL_COUNT;++l){uint32_t x=s->relations[id-1][l];if(x&&x<=s->entity_count&&!seen[x]){seen[x]=1;q[tail++]=x;}} }
    uint32_t reachable=0;for(uint32_t id=1;id<=s->entity_count;++id)reachable+=seen[id]!=0;
    return s->entity_count-reachable;
}
static void build_perf_case(uint32_t wi,uint32_t index,Builder *b,RelState *initial) {
    memset(b,0,sizeof(*b));
    if(wi==0) {
        uint32_t n=index/2;prepare_chain(initial,n,1);initial->budget=100;
        if(index%2==0){emit(b,INS(REL_NEW,2,0,0));emit(b,INS(REL_SET,2,0,1));emit(b,INS(REL_COPY,1,2,0));}
        else emit(b,INS(REL_GET,1,1,0));
        emit(b,INS(REL_HALT,0,0,0));
    } else if(wi==1) {
        uint32_t a=index/16,bv=index%16;rel_state_init(initial,64);initial->entity_count=a+bv;
        for(uint32_t i=0;i<bv;++i) { emit(b,INS(REL_NEW,15,0,0)); }
        emit(b,INS(REL_HALT,0,0,0));
    } else if(wi==2) {
        rel_state_init(initial,16);initial->entity_count=2;initial->regs[1]=1;initial->regs[2]=(index==0?1:2);
        RelInstruction cs[]={INS(REL_JEQ,1,2,3),INS(REL_NEW,3,0,0),INS(REL_HALT,0,0,0),INS(REL_COPY,3,1,0),INS(REL_HALT,0,0,0)};
        memcpy(b->code,cs,sizeof(cs));b->count=5;
    } else if(wi==3) {
        uint32_t entry[5],n1=index/4,n2=index%4;compile_cm2(b,entry);rel_state_init(initial,100);initial->entity_count=n1+n2;initial->regs[1]=n1;initial->regs[2]=n2?n1+n2:0;
        for(uint32_t id=2;id<=n1;++id)initial->relations[id-1][0]=id-1;
        for(uint32_t id=n1+2;id<=n1+n2;++id)initial->relations[id-1][0]=id-1;
    } else {
        uint32_t mask=index/9,s=(index%9)/3,t=index%3;uint8_t adj[3][3];
        for(uint32_t u=0;u<3;++u)for(uint32_t v=0;v<3;++v)adj[u][v]=(uint8_t)((mask>>(u*3+v))&1u);
        rel_state_init(initial,512);build_graph_query(b,(const uint8_t (*)[3])adj,s,t);
    }
}
static uint64_t execute_c(const RelProgram *p,RelState *s) {
    uint64_t start=now_ns(),guard=0;while(s->status==REL_RUNNING&&guard++<=s->budget+1)(void)rel_step_c(s,p);return now_ns()-start;
}
static uint64_t execute_asm(const RelProgram *p,RelState *s) {
    uint64_t start=now_ns(),guard=0;while(s->status==REL_RUNNING&&guard++<=s->budget+1)(void)rel_step_asm(s,p);return now_ns()-start;
}
static int perf_workload(uint32_t wi,PerfSample *sample) {
    memset(sample,0,sizeof(*sample));uint64_t start=now_ns(),t=now_ns();FILE *spool=tmpfile();
    if(!spool){perror("tmpfile");return 0;}
    /* Build a temporary sequential workload file so file loading and bytecode decoding are timed separately. */
    for(uint32_t i=0;i<perf_workloads[wi].cases;++i) {
        Builder b;RelState initial;build_perf_case(wi,i,&b,&initial);size_t n=0;uint8_t *image=encode(b.code,b.count,&n);
        if(!image||n>UINT32_MAX){free(image);fclose(spool);return 0;}
        uint8_t prefix[4];put32(prefix,(uint32_t)n);
        int ok=fwrite(prefix,1,sizeof(prefix),spool)==sizeof(prefix) && fwrite(&initial,1,sizeof(initial),spool)==sizeof(initial) && fwrite(image,1,n,spool)==n;
        free(image);if(!ok){fclose(spool);return 0;}
    }
    if(fflush(spool)!=0||fseek(spool,0,SEEK_SET)!=0){fclose(spool);return 0;}
    sample->construction_ns+=now_ns()-t;
    size_t max_image=REL_HEADER_SIZE+(size_t)BUILDER_CAP*REL_INSTRUCTION_SIZE;
    uint8_t *image=malloc(max_image);if(!image){fclose(spool);return 0;}
    for(uint32_t i=0;i<perf_workloads[wi].cases;++i) {
        uint8_t prefix[4];RelState initial;
        t=now_ns();int loaded=fread(prefix,1,sizeof(prefix),spool)==sizeof(prefix) && fread(&initial,1,sizeof(initial),spool)==sizeof(initial);
        uint32_t n=loaded?(uint32_t)prefix[0]|((uint32_t)prefix[1]<<8)|((uint32_t)prefix[2]<<16)|((uint32_t)prefix[3]<<24):0;
        loaded=loaded && n<=max_image && fread(image,1,n,spool)==n;
        sample->loading_ns+=now_ns()-t;
        if(!loaded){free(image);fclose(spool);return 0;}
        RelProgram p={0};RelLoadError e={0};t=now_ns();int ok=rel_decode(image,n,&p,&e);sample->decoding_ns+=now_ns()-t;
        if(!ok){fprintf(stderr,"benchmark input failed validation at %u.%s\n",e.instruction,e.field);free(image);fclose(spool);return 0;}
        RelState c,a;t=now_ns();c=initial;a=c;sample->initialization_ns+=now_ns()-t;
        sample->c_execution_ns+=execute_c(&p,&c);sample->asm_execution_ns+=execute_asm(&p,&a);
        t=now_ns();ok=rel_state_equal(&c,&a,NULL);sample->verification_ns+=now_ns()-t;
        if(!ok){fprintf(stderr,"benchmark C/ASM mismatch in %s case %u\n",perf_workloads[wi].name,i);rel_program_free(&p);free(image);fclose(spool);return 0;}
        sample->programs++;sample->program_bytes+=n;sample->native_program_bytes+=sizeof(RelProgram)+(uint64_t)p.count*sizeof(RelInstruction);sample->state_bytes+=sizeof(RelState);
        sample->entity_slots_used+=c.entity_count;sample->entity_slots_free+=REL_ENTITY_LIMIT-c.entity_count;
        uint32_t relation_used=0;for(uint32_t x=0;x<REL_ENTITY_LIMIT;++x)for(uint32_t y=0;y<REL_LABEL_COUNT;++y)relation_used+=c.relations[x][y]!=0;
        sample->relation_slots_used+=relation_used;sample->relation_slots_free+=REL_ENTITY_LIMIT*REL_LABEL_COUNT-relation_used;
        sample->searches+=c.searches;sample->allocations+=c.allocations;sample->unreachable+=unreachable_count(&c);
        if(c.entity_count){sample->entity_byte_ratio_milli+=(uint64_t)sizeof(RelState)*1000/c.entity_count;sample->entity_ratio_cases++;}
        if(relation_used){sample->relation_byte_ratio_milli+=(uint64_t)sizeof(RelState)*1000/relation_used;sample->relation_ratio_cases++;}
        rel_program_free(&p);
    }
    free(image);fclose(spool);sample->total_ns=now_ns()-start;return 1;
}
static void print_perf_sample(FILE *f,const PerfSample *s) {
    fprintf(f,"{\"total_ns\":%" PRIu64 ",\"construction_ns\":%" PRIu64 ",\"loading_ns\":%" PRIu64 ",\"decoding_ns\":%" PRIu64 ",\"initialization_ns\":%" PRIu64 ",\"c_execution_ns\":%" PRIu64 ",\"asm_execution_ns\":%" PRIu64 ",\"verification_ns\":%" PRIu64 ",\"programs\":%" PRIu64 ",\"bytecode_file_bytes_sum\":%" PRIu64 ",\"native_program_bytes_sum\":%" PRIu64 ",\"state_bytes_sum\":%" PRIu64 ",\"entity_slots_used_sum\":%" PRIu64 ",\"entity_slots_free_sum\":%" PRIu64 ",\"relation_slots_used_sum\":%" PRIu64 ",\"relation_slots_free_sum\":%" PRIu64 ",\"searches\":%" PRIu64 ",\"allocations\":%" PRIu64 ",\"unreachable_entities\":%" PRIu64 ",\"mean_bytes_per_occupied_entity_milli\":%" PRIu64 ",\"mean_bytes_per_occupied_relation_milli\":%" PRIu64 "}",s->total_ns,s->construction_ns,s->loading_ns,s->decoding_ns,s->initialization_ns,s->c_execution_ns,s->asm_execution_ns,s->verification_ns,s->programs,s->program_bytes,s->native_program_bytes,s->state_bytes,s->entity_slots_used,s->entity_slots_free,s->relation_slots_used,s->relation_slots_free,s->searches,s->allocations,s->unreachable,s->entity_ratio_cases?s->entity_byte_ratio_milli/s->entity_ratio_cases:0,s->relation_ratio_cases?s->relation_byte_ratio_milli/s->relation_ratio_cases:0);
}
static int benchmark_raw(const char *path,uint32_t warmups,uint32_t runs) {
    if(runs==0||runs>1000||warmups>1000){fprintf(stderr,"invalid benchmark run counts\n");return 0;}
    FILE*f=fopen(path,"w");if(!f){perror(path);return 0;}
    fprintf(f,"{\"warmups\":%u,\"runs\":%u,\"workloads\":{",warmups,runs);
    for(uint32_t wi=0;wi<sizeof(perf_workloads)/sizeof(perf_workloads[0]);++wi) {
        for(uint32_t i=0;i<warmups;++i){PerfSample warm;if(!perf_workload(wi,&warm)){fclose(f);return 0;}}
        fprintf(f,"%s\"%s\":[",wi?",":"",perf_workloads[wi].name);
        for(uint32_t i=0;i<runs;++i){PerfSample s;if(!perf_workload(wi,&s)){fclose(f);return 0;}if(i)fputc(',',f);print_perf_sample(f,&s);}
        fputc(']',f);
    }
    fprintf(f,"}}\n");fclose(f);return 1;
}

int main(int argc,char **argv) {
    uint32_t nprog=20000;const char *trace_path=NULL,*campaign_path=NULL;
    uint32_t warmups=10,runs=100;const char *bench_path=NULL;
    for(int i=1;i<argc;++i){if(strcmp(argv[i],"--campaign")==0&&i+1<argc)nprog=(uint32_t)strtoul(argv[++i],NULL,10);else if(strcmp(argv[i],"--trace")==0&&i+1<argc)trace_path=argv[++i];else if(strcmp(argv[i],"--summary")==0&&i+1<argc)campaign_path=argv[++i];else if(strcmp(argv[i],"--bench-raw")==0&&i+1<argc)bench_path=argv[++i];else if(strcmp(argv[i],"--warmups")==0&&i+1<argc)warmups=(uint32_t)strtoul(argv[++i],NULL,10);else if(strcmp(argv[i],"--runs")==0&&i+1<argc)runs=(uint32_t)strtoul(argv[++i],NULL,10);else if(strcmp(argv[i],"--self-test")!=0){fprintf(stderr,"usage: %s [--self-test] [--campaign N] [--trace FILE] [--summary FILE] [--bench-raw FILE --warmups N --runs N]\n",argv[0]);return 2;}}
    if(bench_path)return benchmark_raw(bench_path,warmups,runs)?0:1;
    test_loader();test_execution_edges();test_unary();test_addition();test_conditionals();test_cm2();test_graphs();
    CampaignStats cs={0};campaign(nprog,&cs);
    printf("campaign: %u programs; seed: 20261206; step/state comparisons: %" PRIu64 "; jumps taken/not taken: %" PRIu64 "/%" PRIu64 "; divergences: %" PRIu64 "\n",nprog,cs.comparisons,cs.branches_taken,cs.branches_not_taken,cs.divergences);
    if(trace_path&&!write_trace(trace_path))failures++;
    if(campaign_path&&!write_campaign_json(campaign_path,nprog,&cs))failures++;
    if(cs.divergences)failures++;
    if(failures){fprintf(stderr,"%d check(s) failed\n",failures);return 1;}
    puts("all native REL conformance checks passed");return 0;
}
