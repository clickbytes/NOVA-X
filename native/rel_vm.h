#ifndef REL_VM_H
#define REL_VM_H

#include <stddef.h>
#include <stdint.h>

#define REL_REGISTER_COUNT 16u
#define REL_ENTITY_LIMIT 32u
#define REL_LABEL_COUNT 4u
#define REL_HEADER_SIZE 20u
#define REL_INSTRUCTION_SIZE 16u
#define REL_FORMAT_VERSION 1u

enum RelOpcode { REL_NEW=1, REL_GET=2, REL_SET=3, REL_COPY=4, REL_JEQ=5, REL_HALT=6 };
enum RelStatus { REL_RUNNING=0, REL_HALTED=1, REL_EXHAUSTED=2, REL_FAILED=3 };
enum RelError { REL_ERR_NONE=0, REL_ERR_BUDGET=1, REL_ERR_OOM=2, REL_ERR_NULL_SOURCE=3, REL_ERR_BAD_ENTITY=4, REL_ERR_BAD_OPCODE=5 };

typedef struct { uint32_t opcode, a, b, c; } RelInstruction;
typedef struct { uint32_t count, reserved; RelInstruction *code; } RelProgram;

typedef struct {
    uint32_t pc, status, error, reserved;
    uint64_t attempts, executed, budget, cost_steps, searches, allocations, relation_writes;
    uint32_t regs[REL_REGISTER_COUNT];
    uint32_t entity_count;
    uint32_t relations[REL_ENTITY_LIMIT][REL_LABEL_COUNT];
} RelState;

typedef struct {
    uint32_t instruction;
    char field[24];
    char reason[48];
} RelLoadError;

int rel_decode(const uint8_t *bytes, size_t length, RelProgram *out, RelLoadError *error);
void rel_program_free(RelProgram *program);
void rel_state_init(RelState *state, uint64_t budget);
int rel_step_c(RelState *state, const RelProgram *program);
int rel_step_asm(RelState *state, const RelProgram *program);
int rel_state_equal(const RelState *left, const RelState *right, const char **field);

_Static_assert(sizeof(RelInstruction) == 16, "instruction must be 16 bytes");
_Static_assert(offsetof(RelInstruction, opcode) == 0, "opcode offset");
_Static_assert(offsetof(RelInstruction, a) == 4, "operand a offset");
_Static_assert(offsetof(RelInstruction, b) == 8, "operand b offset");
_Static_assert(offsetof(RelInstruction, c) == 12, "operand c offset");
_Static_assert(offsetof(RelProgram, count) == 0, "program count offset");
_Static_assert(offsetof(RelProgram, code) == 8, "program pointer offset");
_Static_assert(sizeof(RelProgram) == 16, "program size");
_Static_assert(offsetof(RelState, pc) == 0, "state pc offset");
_Static_assert(offsetof(RelState, status) == 4, "state status offset");
_Static_assert(offsetof(RelState, error) == 8, "state error offset");
_Static_assert(offsetof(RelState, attempts) == 16, "state attempts offset");
_Static_assert(offsetof(RelState, executed) == 24, "state executed offset");
_Static_assert(offsetof(RelState, budget) == 32, "state budget offset");
_Static_assert(offsetof(RelState, cost_steps) == 40, "state cost offset");
_Static_assert(offsetof(RelState, searches) == 48, "state searches offset");
_Static_assert(offsetof(RelState, allocations) == 56, "state allocations offset");
_Static_assert(offsetof(RelState, relation_writes) == 64, "state relation writes offset");
_Static_assert(offsetof(RelState, regs) == 72, "state registers offset");
_Static_assert(offsetof(RelState, entity_count) == 136, "state entity count offset");
_Static_assert(offsetof(RelState, relations) == 140, "state relations offset");
_Static_assert(sizeof(RelState) == 656, "state size");

#endif
