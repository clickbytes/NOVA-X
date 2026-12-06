// X08 differential testbench: Verilated rel_core against native/rel_vm.c (rel_step_c), one step at a time.
// The campaign generator and encoding are copied from native/harness.c so the inherited stream
// (seed 20261206, budget 128, 20000 programs) is reproduced against the RTL.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <string>
#include "Vrel_core.h"
#include "Vrel_core___024root.h"
#define _Static_assert static_assert
extern "C" {
#include "rel_vm.h"
}

#define INS(op_, a_, b_, c_) (RelInstruction{(op_), (a_), (b_), (c_)})
static const uint64_t CAMPAIGN_SEED = 20261206ull;
static const uint64_t RUN_BUDGET = 128;
static uint64_t splitmix64(uint64_t *x) {
    uint64_t z = (*x += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; return z ^ (z >> 31);
}
struct Builder { RelInstruction code[1024]; uint32_t count; };
static void emit(Builder *b, RelInstruction i) { b->code[b->count++] = i; }
static void generate_program(Builder *b, uint64_t *rng) {
    memset(b, 0, sizeof(*b)); uint32_t n = 1u + (uint32_t)(splitmix64(rng) % 24u);
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t op = 1u + (uint32_t)(splitmix64(rng) % 6u), a = (uint32_t)(splitmix64(rng) % 16u),
                 d = (uint32_t)(splitmix64(rng) % 16u), x = (uint32_t)(splitmix64(rng));
        switch (op) {
        case REL_NEW: emit(b, INS(op, a, 0, 0)); break;
        case REL_GET: emit(b, INS(op, a, d, x % REL_LABEL_COUNT)); break;
        case REL_SET: emit(b, INS(op, a, x % REL_LABEL_COUNT, d)); break;
        case REL_COPY: emit(b, INS(op, a, d, 0)); break;
        case REL_JEQ: emit(b, INS(op, a, d, x % n)); break;
        default: emit(b, INS(op, 0, 0, 0)); break;
        }
    }
}
static void put32(uint8_t *p, uint32_t x) { p[0] = x; p[1] = x >> 8; p[2] = x >> 16; p[3] = x >> 24; }
static bool load_code(const RelInstruction *code, uint32_t count, RelProgram *program) {
    size_t len = REL_HEADER_SIZE + (size_t)count * REL_INSTRUCTION_SIZE; uint8_t *bytes = (uint8_t *)calloc(len ? len : 1, 1);
    memcpy(bytes, "REL1", 4); bytes[4] = 1; bytes[6] = 20; bytes[8] = 16; put32(bytes + 12, count);
    for (uint32_t i = 0; i < count; ++i) { uint8_t *p = bytes + 20 + (size_t)i * 16; put32(p, code[i].opcode); put32(p + 4, code[i].a); put32(p + 8, code[i].b); put32(p + 12, code[i].c); }
    RelLoadError e; int ok = rel_decode(bytes, len, program, &e); free(bytes); return ok != 0;
}

struct Dut {
    Vrel_core *m; Vrel_core___024root *r;
    Dut() { m = new Vrel_core; r = m->rootp; m->clk = 0; m->rst_n = 1; m->load = 0; m->step = 0; m->budget_in = 0; m->prog_count = 0; for (int i = 0; i < 4; i++) m->instr[i] = 0; m->eval(); }
    void tick() { m->clk = 0; m->eval(); m->clk = 1; m->eval(); m->clk = 0; m->eval(); }
    void reset() { m->rst_n = 0; tick(); m->rst_n = 1; }
    void load(uint64_t budget) { m->load = 1; m->budget_in = budget; tick(); m->load = 0; }
    void poke(const RelState *s) {
        r->rel_core__DOT__pc = s->pc; r->rel_core__DOT__status = s->status; r->rel_core__DOT__error = s->error;
        r->rel_core__DOT__attempts = s->attempts; r->rel_core__DOT__executed = s->executed; r->rel_core__DOT__budget = s->budget;
        r->rel_core__DOT__cost_steps = s->cost_steps; r->rel_core__DOT__searches = s->searches;
        r->rel_core__DOT__allocations = s->allocations; r->rel_core__DOT__relation_writes = s->relation_writes;
        r->rel_core__DOT__entity_count = s->entity_count;
        for (int i = 0; i < 16; i++) r->rel_core__DOT__regs[i] = s->regs[i];
        for (int e = 0; e < 32; e++) for (int l = 0; l < 4; l++) r->rel_core__DOT__rel[e * 4 + l] = s->relations[e][l];
        m->eval();
    }
    void step(const RelInstruction *code, uint32_t count) {
        uint32_t pc = r->rel_core__DOT__pc;
        RelInstruction in = pc < count ? code[pc] : RelInstruction{0, 0, 0, 0};
        m->instr[0] = in.opcode; m->instr[1] = in.a; m->instr[2] = in.b; m->instr[3] = in.c; m->prog_count = count;
        m->step = 1; tick(); m->step = 0;
    }
    const char *diff(const RelState *s) {
#define CMP(f, v) if ((uint64_t)(v) != (uint64_t)s->f) return #f
        CMP(pc, r->rel_core__DOT__pc); CMP(status, r->rel_core__DOT__status); CMP(error, r->rel_core__DOT__error);
        CMP(attempts, r->rel_core__DOT__attempts); CMP(executed, r->rel_core__DOT__executed); CMP(budget, r->rel_core__DOT__budget);
        CMP(cost_steps, r->rel_core__DOT__cost_steps); CMP(searches, r->rel_core__DOT__searches);
        CMP(allocations, r->rel_core__DOT__allocations); CMP(relation_writes, r->rel_core__DOT__relation_writes);
        CMP(entity_count, r->rel_core__DOT__entity_count);
#undef CMP
        for (int i = 0; i < 16; i++) if (r->rel_core__DOT__regs[i] != s->regs[i]) return "regs";
        for (int e = 0; e < 32; e++) for (int l = 0; l < 4; l++) if (r->rel_core__DOT__rel[e * 4 + l] != s->relations[e][l]) return "relations";
        return nullptr;
    }
};

static uint64_t comparisons = 0, divergences = 0, programs = 0;
static uint64_t term[4], errs[6];
static char first_div[64];

// Run a program on both models, comparing the full state after every step and one terminal call.
static void run_pair(Dut &d, const RelInstruction *code, uint32_t count, const RelProgram *p, RelState &c, const char *tag, uint64_t guard_extra) {
    const char *f = d.diff(&c);
    if (f) { divergences++; snprintf(first_div, sizeof first_div, "%s initial %s", tag, f); return; }
    uint64_t guard = 0;
    while (c.status == REL_RUNNING && guard++ < c.budget + guard_extra) {
        rel_step_c(&c, p); d.step(code, count); comparisons++;
        f = d.diff(&c);
        if (f) { divergences++; if (!first_div[0]) snprintf(first_div, sizeof first_div, "%s step %llu %s", tag, (unsigned long long)guard, f); return; }
    }
    if (c.status != REL_RUNNING) {
        RelState before = c; rel_step_c(&c, p); d.step(code, count); comparisons++;
        f = d.diff(&c);
        if (f || !rel_state_equal(&before, &c, nullptr)) { divergences++; if (!first_div[0]) snprintf(first_div, sizeof first_div, "%s terminal idempotence %s", tag, f ? f : "c"); }
        term[c.status]++; if (c.status == REL_FAILED && c.error < 6) errs[c.error]++;
    }
}

int main(int argc, char **argv) {
    uint32_t campaign_n = 20000, extended_n = 200000;
    for (int i = 1; i < argc; i++) { if (!strcmp(argv[i], "--campaign") && i + 1 < argc) campaign_n = atoi(argv[++i]); if (!strcmp(argv[i], "--extended") && i + 1 < argc) extended_n = atoi(argv[++i]); }
    Dut d; d.reset();
    // 1. Inherited campaign stream.
    uint64_t rng = CAMPAIGN_SEED;
    for (uint32_t i = 0; i < campaign_n; i++) {
        Builder b; generate_program(&b, &rng); RelProgram p{}; if (!load_code(b.code, b.count, &p)) { fprintf(stderr, "invalid generated program\n"); return 2; }
        RelState c; rel_state_init(&c, RUN_BUDGET); d.load(RUN_BUDGET); programs++;
        run_pair(d, b.code, b.count, &p, c, "campaign", 2); rel_program_free(&p);
    }
    uint64_t campaign_comparisons = comparisons, campaign_div = divergences;
    // 2. Extended campaign: random budgets, random initial states (reaches BAD_ENTITY and OOM), invalid opcodes.
    uint64_t r2 = 0xA5A5F00D20261206ull; uint64_t ext_cmp0 = comparisons;
    for (uint32_t i = 0; i < extended_n; i++) {
        Builder b; generate_program(&b, &r2); uint32_t n = b.count;
        for (uint32_t k = 0; k < n; k++) if (splitmix64(&r2) % 40 == 0) {
            uint32_t op = (uint32_t)(splitmix64(&r2) % 12), a = splitmix64(&r2) % 16, x = splitmix64(&r2) % 16, y = (uint32_t)splitmix64(&r2);
            if (op >= 1 && op <= 6) { // operands stay decoder-valid for real opcodes
                switch (op) {
                case REL_NEW: b.code[k] = INS(op, a, 0, 0); break;
                case REL_GET: b.code[k] = INS(op, a, x, y % REL_LABEL_COUNT); break;
                case REL_SET: b.code[k] = INS(op, a, y % REL_LABEL_COUNT, x); break;
                case REL_COPY: b.code[k] = INS(op, a, x, 0); break;
                case REL_JEQ: b.code[k] = INS(op, a, x, y % n); break;
                default: b.code[k] = INS(op, 0, 0, 0); break;
                }
            } else { b.code[k].opcode = op == 0 ? 0 : 6 + op; } // invalid opcodes 0 and 7..11 keep the other fields
        }
        RelProgram p{}; p.count = n; p.code = b.code; // bypass the loader on purpose: the core must also fail invalid opcodes
        RelState c; rel_state_init(&c, splitmix64(&r2) % 40);
        if (splitmix64(&r2) % 2) {
            c.entity_count = splitmix64(&r2) % 33;
            for (int k = 1; k < 16; k++) c.regs[k] = splitmix64(&r2) % 36;
            for (int e = 0; e < 32; e++) for (int l = 0; l < 4; l++) c.relations[e][l] = splitmix64(&r2) % 33;
        }
        // keep operand fields decoder-valid for opcodes 1..6 (the loader contract), but allow any opcode value
        d.load(c.budget); d.poke(&c); programs++;
        run_pair(d, b.code, n, &p, c, "extended", 2);
    }
    printf("{\n  \"gate\": \"X08\",\n  \"programs\": %llu,\n  \"campaign_programs\": %u,\n  \"campaign_comparisons\": %llu,\n  \"campaign_divergences\": %llu,\n",
           (unsigned long long)programs, campaign_n, (unsigned long long)campaign_comparisons, (unsigned long long)campaign_div);
    printf("  \"extended_programs\": %u,\n  \"extended_comparisons\": %llu,\n  \"comparisons\": %llu,\n  \"divergences\": %llu,\n", extended_n, (unsigned long long)(comparisons - ext_cmp0), (unsigned long long)comparisons, (unsigned long long)divergences);
    printf("  \"terminal\": {\"running\": %llu, \"halted\": %llu, \"exhausted\": %llu, \"failed\": %llu},\n", (unsigned long long)term[0], (unsigned long long)term[1], (unsigned long long)term[2], (unsigned long long)term[3]);
    printf("  \"error_counts\": {\"budget\": %llu, \"oom\": %llu, \"null_source\": %llu, \"bad_entity\": %llu, \"bad_opcode\": %llu},\n", (unsigned long long)errs[1], (unsigned long long)errs[2], (unsigned long long)errs[3], (unsigned long long)errs[4], (unsigned long long)errs[5]);
    printf("  \"first_divergence\": \"%s\"\n}\n", first_div);
    return divergences ? 1 : 0;
}
