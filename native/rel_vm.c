#include "rel_vm.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint16_t le16(const uint8_t *p) { return (uint16_t)p[0] | (uint16_t)((uint16_t)p[1] << 8); }
static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static void load_error(RelLoadError *e, uint32_t instruction, const char *field, const char *reason) {
    if (!e) return;
    memset(e, 0, sizeof(*e));
    e->instruction = instruction;
    snprintf(e->field, sizeof(e->field), "%s", field);
    snprintf(e->reason, sizeof(e->reason), "%s", reason);
}
static int valid_reg(uint32_t x) { return x < REL_REGISTER_COUNT; }
static int check_reg(uint32_t x, uint32_t pc, const char *field, RelLoadError *e) {
    if (valid_reg(x)) return 1;
    load_error(e, pc, field, "register out of range");
    return 0;
}
static int check_reserved(uint32_t x, uint32_t pc, const char *field, RelLoadError *e) {
    if (x == 0) return 1;
    load_error(e, pc, field, "reserved operand must be zero");
    return 0;
}

int rel_decode(const uint8_t *bytes, size_t length, RelProgram *out, RelLoadError *error) {
    if (out) memset(out, 0, sizeof(*out));
    if (error) memset(error, 0, sizeof(*error));
    if (!out || !bytes) { load_error(error, UINT32_MAX, "file", "null input or output"); return 0; }
    if (length < REL_HEADER_SIZE) { load_error(error, UINT32_MAX, "header", "truncated header"); return 0; }
    if (memcmp(bytes, "REL1", 4) != 0) { load_error(error, UINT32_MAX, "magic", "expected REL1"); return 0; }
    if (le16(bytes + 4) != REL_FORMAT_VERSION) { load_error(error, UINT32_MAX, "version", "unsupported format version"); return 0; }
    if (le16(bytes + 6) != REL_HEADER_SIZE) { load_error(error, UINT32_MAX, "header_size", "unexpected header size"); return 0; }
    if (le16(bytes + 8) != REL_INSTRUCTION_SIZE) { load_error(error, UINT32_MAX, "instruction_size", "unexpected instruction size"); return 0; }
    if (le16(bytes + 10) != 0) { load_error(error, UINT32_MAX, "flags", "reserved flags must be zero"); return 0; }
    uint32_t count = le32(bytes + 12);
    if (le32(bytes + 16) != 0) { load_error(error, UINT32_MAX, "reserved", "reserved header field must be zero"); return 0; }
    if ((uint64_t)count * REL_INSTRUCTION_SIZE + REL_HEADER_SIZE != (uint64_t)length) {
        load_error(error, UINT32_MAX, "length", "file length does not match instruction count");
        return 0;
    }
    if ((uint64_t)count * sizeof(RelInstruction) > SIZE_MAX) {
        load_error(error, UINT32_MAX, "count", "instruction array is too large");
        return 0;
    }
    RelInstruction *code = count ? calloc((size_t)count, sizeof(*code)) : NULL;
    if (count && !code) { load_error(error, UINT32_MAX, "memory", "out of memory decoding program"); return 0; }
    for (uint32_t pc = 0; pc < count; ++pc) {
        const uint8_t *p = bytes + REL_HEADER_SIZE + (size_t)pc * REL_INSTRUCTION_SIZE;
        RelInstruction ins = { le32(p), le32(p + 4), le32(p + 8), le32(p + 12) };
        code[pc] = ins;
        int ok = 1;
        switch (ins.opcode) {
        case REL_NEW:
            ok = check_reg(ins.a, pc, "a", error) && check_reserved(ins.b, pc, "b", error) && check_reserved(ins.c, pc, "c", error);
            break;
        case REL_GET:
            ok = check_reg(ins.a, pc, "a", error) && check_reg(ins.b, pc, "b", error);
            if (ok && ins.c >= REL_LABEL_COUNT) { load_error(error, pc, "c", "relation label out of range"); ok = 0; }
            break;
        case REL_SET:
            ok = check_reg(ins.a, pc, "a", error);
            if (ok && ins.b >= REL_LABEL_COUNT) { load_error(error, pc, "b", "relation label out of range"); ok = 0; }
            if (ok) ok = check_reg(ins.c, pc, "c", error);
            break;
        case REL_COPY:
            ok = check_reg(ins.a, pc, "a", error) && check_reg(ins.b, pc, "b", error) && check_reserved(ins.c, pc, "c", error);
            break;
        case REL_JEQ:
            ok = check_reg(ins.a, pc, "a", error) && check_reg(ins.b, pc, "b", error);
            if (ok && ins.c >= count) { load_error(error, pc, "c", "jump target out of range"); ok = 0; }
            break;
        case REL_HALT:
            ok = check_reserved(ins.a, pc, "a", error) && check_reserved(ins.b, pc, "b", error) && check_reserved(ins.c, pc, "c", error);
            break;
        default:
            load_error(error, pc, "opcode", "unknown opcode");
            ok = 0;
            break;
        }
        if (!ok) { free(code); return 0; }
    }
    out->count = count;
    out->code = code;
    return 1;
}

void rel_program_free(RelProgram *program) {
    if (!program) return;
    free(program->code);
    memset(program, 0, sizeof(*program));
}

void rel_state_init(RelState *state, uint64_t budget) {
    memset(state, 0, sizeof(*state));
    state->status = REL_RUNNING;
    state->budget = budget;
}

static int fail_step(RelState *s, uint32_t error) {
    s->status = REL_FAILED;
    s->error = error;
    return (int)s->status;
}

int rel_step_c(RelState *s, const RelProgram *p) {
    if (s->status != REL_RUNNING) return (int)s->status;
    s->attempts++;
    if (s->pc >= p->count) { s->status = REL_EXHAUSTED; return (int)s->status; }
    if (s->executed >= s->budget) return fail_step(s, REL_ERR_BUDGET);
    const RelInstruction in = p->code[s->pc];
    uint32_t next_pc = s->pc + 1;
    uint32_t write_reg = UINT32_MAX, write_value = 0;
    uint32_t relation_index = UINT32_MAX, relation_value = 0;
    uint32_t local_cost_search = 0, local_cost_alloc = 0, local_cost_relation = 0;
    switch (in.opcode) {
    case REL_NEW:
        if (s->entity_count >= REL_ENTITY_LIMIT) return fail_step(s, REL_ERR_OOM);
        s->entity_count++;
        write_reg = in.a;
        write_value = s->entity_count;
        local_cost_alloc = 1;
        break;
    case REL_GET: {
        uint32_t base = s->regs[in.b];
        if (base > s->entity_count) return fail_step(s, REL_ERR_BAD_ENTITY);
        uint32_t value = 0;
        if (base != 0) value = s->relations[base - 1][in.c];
        write_reg = in.a;
        write_value = value;
        local_cost_search = 1;
        break;
    }
    case REL_SET: {
        uint32_t base = s->regs[in.a];
        uint32_t target = s->regs[in.c];
        if (base == 0) return fail_step(s, REL_ERR_NULL_SOURCE);
        if (base > s->entity_count || target > s->entity_count) return fail_step(s, REL_ERR_BAD_ENTITY);
        relation_index = (base - 1) * REL_LABEL_COUNT + in.b;
        relation_value = target;
        local_cost_search = 1;
        local_cost_relation = 1;
        break;
    }
    case REL_COPY:
        write_reg = in.a;
        write_value = s->regs[in.b];
        break;
    case REL_JEQ:
        if (s->regs[in.a] == s->regs[in.b]) next_pc = in.c;
        break;
    case REL_HALT:
        s->status = REL_HALTED;
        break;
    default:
        return fail_step(s, REL_ERR_BAD_OPCODE);
    }
    /* Commit only after all checks; read operands above observe the same pre-write state. */
    if (write_reg != UINT32_MAX && write_reg != 0) s->regs[write_reg] = write_value;
    if (relation_index != UINT32_MAX) s->relations[relation_index / REL_LABEL_COUNT][relation_index % REL_LABEL_COUNT] = relation_value;
    s->pc = next_pc;
    s->executed++;
    s->cost_steps++;
    s->searches += local_cost_search;
    s->allocations += local_cost_alloc;
    s->relation_writes += local_cost_relation;
    return (int)s->status;
}

int rel_state_equal(const RelState *a, const RelState *b, const char **field) {
#define EQ_FIELD(name) do { if (a->name != b->name) { if (field) *field = #name; return 0; } } while (0)
    EQ_FIELD(pc); EQ_FIELD(status); EQ_FIELD(error); EQ_FIELD(attempts); EQ_FIELD(executed);
    EQ_FIELD(budget); EQ_FIELD(cost_steps); EQ_FIELD(searches); EQ_FIELD(allocations);
    EQ_FIELD(relation_writes); EQ_FIELD(entity_count);
    for (size_t i = 0; i < REL_REGISTER_COUNT; ++i) if (a->regs[i] != b->regs[i]) { if (field) *field = "regs"; return 0; }
    for (size_t i = 0; i < REL_ENTITY_LIMIT; ++i) for (size_t j = 0; j < REL_LABEL_COUNT; ++j)
        if (a->relations[i][j] != b->relations[i][j]) { if (field) *field = "relations"; return 0; }
    if (field) *field = NULL;
    return 1;
#undef EQ_FIELD
}
