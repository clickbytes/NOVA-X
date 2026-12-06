#include "rel_vm_offsets.h"

    .intel_syntax noprefix
    .text
    .globl rel_step_asm
    .type rel_step_asm, @function
rel_step_asm:
    push r12
    push r13
    push rbx
    mov r12, rdi
    mov r13, rsi

    cmp DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_RUNNING
    jne .Lreturn_status
    add QWORD PTR [r12 + REL_ATTEMPTS_OFF], 1

    mov eax, DWORD PTR [r12]
    cmp eax, DWORD PTR [r13 + REL_PROGRAM_COUNT_OFF]
    jae .Lexhausted
    mov rax, QWORD PTR [r12 + REL_EXECUTED_OFF]
    cmp rax, QWORD PTR [r12 + REL_BUDGET_OFF]
    jae .Lbudget

    mov rbx, QWORD PTR [r13 + REL_PROGRAM_CODE_OFF]
    mov eax, DWORD PTR [r12]
    shl rax, 4
    add rbx, rax
    mov eax, DWORD PTR [rbx]
    cmp eax, REL_OP_NEW
    je .Lnew
    cmp eax, REL_OP_GET
    je .Lget
    cmp eax, REL_OP_SET
    je .Lset
    cmp eax, REL_OP_COPY
    je .Lcopy
    cmp eax, REL_OP_JEQ
    je .Ljeq
    cmp eax, REL_OP_HALT
    je .Lhalt
    jmp .Lbad_opcode

.Lnew:
    mov eax, DWORD PTR [r12 + REL_ENTITY_COUNT_OFF]
    cmp eax, REL_ENTITY_LIMIT
    jae .Loom
    inc eax
    mov DWORD PTR [r12 + REL_ENTITY_COUNT_OFF], eax
    add QWORD PTR [r12 + REL_ALLOCATIONS_OFF], 1
    mov ecx, DWORD PTR [rbx + 4]
    test ecx, ecx
    jz .Ladvance
    mov DWORD PTR [r12 + REL_REGS_OFF + rcx*4], eax
    jmp .Ladvance

.Lget:
    mov r8d, DWORD PTR [rbx + 4]       /* destination register */
    mov r9d, DWORD PTR [rbx + 8]       /* source register */
    mov r9d, DWORD PTR [r12 + REL_REGS_OFF + r9*4]
    cmp r9d, DWORD PTR [r12 + REL_ENTITY_COUNT_OFF]
    ja .Lbad_entity
    xor eax, eax
    test r9d, r9d
    jz .Lget_write
    dec r9d
    shl r9d, 2
    mov ecx, DWORD PTR [rbx + 12]
    add r9d, ecx
    mov eax, DWORD PTR [r12 + REL_RELATIONS_OFF + r9*4]
.Lget_write:
    test r8d, r8d
    jz .Lget_cost
    mov DWORD PTR [r12 + REL_REGS_OFF + r8*4], eax
.Lget_cost:
    add QWORD PTR [r12 + REL_SEARCHES_OFF], 1
    jmp .Ladvance

.Lset:
    mov r8d, DWORD PTR [rbx + 4]       /* relation source register */
    mov r8d, DWORD PTR [r12 + REL_REGS_OFF + r8*4]
    test r8d, r8d
    jz .Lnull_source
    mov r9d, DWORD PTR [rbx + 12]      /* relation target register */
    mov r9d, DWORD PTR [r12 + REL_REGS_OFF + r9*4]
    cmp r8d, DWORD PTR [r12 + REL_ENTITY_COUNT_OFF]
    ja .Lbad_entity
    cmp r9d, DWORD PTR [r12 + REL_ENTITY_COUNT_OFF]
    ja .Lbad_entity
    dec r8d
    shl r8d, 2
    add r8d, DWORD PTR [rbx + 8]        /* relation label */
    mov DWORD PTR [r12 + REL_RELATIONS_OFF + r8*4], r9d
    add QWORD PTR [r12 + REL_SEARCHES_OFF], 1
    add QWORD PTR [r12 + REL_RELATION_WRITES_OFF], 1
    jmp .Ladvance

.Lcopy:
    mov r8d, DWORD PTR [rbx + 8]       /* source first: COPY d,d,s is defined */
    mov eax, DWORD PTR [r12 + REL_REGS_OFF + r8*4]
    mov ecx, DWORD PTR [rbx + 4]
    test ecx, ecx
    jz .Ladvance
    mov DWORD PTR [r12 + REL_REGS_OFF + rcx*4], eax
    jmp .Ladvance

.Ljeq:
    mov r8d, DWORD PTR [rbx + 4]
    mov r8d, DWORD PTR [r12 + REL_REGS_OFF + r8*4]
    mov r9d, DWORD PTR [rbx + 8]
    cmp r8d, DWORD PTR [r12 + REL_REGS_OFF + r9*4]
    jne .Ladvance
    mov eax, DWORD PTR [rbx + 12]
    mov DWORD PTR [r12], eax
    jmp .Lsuccess

.Lhalt:
    mov DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_HALTED
    jmp .Ladvance

.Ladvance:
    add DWORD PTR [r12], 1
.Lsuccess:
    add QWORD PTR [r12 + REL_EXECUTED_OFF], 1
    add QWORD PTR [r12 + REL_COST_STEPS_OFF], 1
    jmp .Lreturn_status

.Lexhausted:
    mov DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_EXHAUSTED
    jmp .Lreturn_status
.Lbudget:
    mov DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_FAILED
    mov DWORD PTR [r12 + REL_ERROR_OFF], REL_ERR_BUDGET
    jmp .Lreturn_status
.Loom:
    mov DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_FAILED
    mov DWORD PTR [r12 + REL_ERROR_OFF], REL_ERR_OOM
    jmp .Lreturn_status
.Lnull_source:
    mov DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_FAILED
    mov DWORD PTR [r12 + REL_ERROR_OFF], REL_ERR_NULL_SOURCE
    jmp .Lreturn_status
.Lbad_entity:
    mov DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_FAILED
    mov DWORD PTR [r12 + REL_ERROR_OFF], REL_ERR_BAD_ENTITY
    jmp .Lreturn_status
.Lbad_opcode:
    mov DWORD PTR [r12 + REL_STATUS_OFF], REL_STATUS_FAILED
    mov DWORD PTR [r12 + REL_ERROR_OFF], REL_ERR_BAD_OPCODE
.Lreturn_status:
    mov eax, DWORD PTR [r12 + REL_STATUS_OFF]
    pop rbx
    pop r13
    pop r12
    ret
    .size rel_step_asm, .-rel_step_asm
    .section .note.GNU-stack,"",@progbits
