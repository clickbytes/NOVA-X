# ASM-002 finite REL machine

This document defines the experimental backend used by [I-0008](../iterations/I-0008.md). It is a fixed-capacity implementation for a conformance experiment, not the target memory architecture for NOVA and not a complete language specification.

## Machine state

- Six opcodes: `NEW`, `GET`, `SET`, `COPY`, `JEQ`, and `HALT`.
- Sixteen 32-bit registers. `R0` always reads as null (`0`); instructions that write `R0` discard the value.
- Entity identities are `1` through `32`. `NEW` allocates the next identity. There is no garbage collection, deallocation, or identity reuse.
- Each entity has four relation labels (`0` through `3`). A label holds at most one entity identity; `0` means no relation.
- Entity and relation limits are experimental backend limits. They do not define the abstract memory model of REL.

## Instruction signatures

Each instruction has one 32-bit opcode and three 32-bit operands `a`, `b`, and `c`.

| Opcode | Signature | Effect |
| --- | --- | --- |
| `NEW` | `NEW d` | Allocate one entity and write its identity to `d`; writing `R0` discards the identity but still allocates. The unused operands must be zero. |
| `GET` | `GET d, base, label` | Read the relation at `(register[base], label)` into `d`. A missing relation, including any read from `R0`, yields `R0`. |
| `SET` | `SET base, label, target` | Set `(register[base], label)` to `register[target]`. A target of `R0` removes the relation. A base of `R0` is an execution error. |
| `COPY` | `COPY d, source` | Copy the source register value to `d`. The unused operand must be zero. |
| `JEQ` | `JEQ left, right, pc` | If the register values are equal, set PC to the target instruction; otherwise advance to the next instruction. |
| `HALT` | `HALT` | Succeed and advance PC by one. All operands must be zero. |

Instruction operands are read before any write. In particular, `GET d,d,label` reads the original base register. Relation writes replace the one value for that entity-label pair.

## Bytecode file

Every integer is unsigned little-endian. The decoder rejects a file whose byte length does not exactly match its header.

| Header offset | Size | Meaning | Required value |
| --- | ---: | --- | --- |
| 0 | 4 | Magic | ASCII `REL1` |
| 4 | 2 | Format version | `1` |
| 6 | 2 | Header size | `20` |
| 8 | 2 | Instruction size | `16` |
| 10 | 2 | Flags | `0` |
| 12 | 4 | Instruction count | Number of following records |
| 16 | 4 | Reserved | `0` |

Each instruction record is 16 bytes: opcode `u32`, operand `a` `u32`, operand `b` `u32`, operand `c` `u32`. Opcode-specific unused operands are reserved and must be zero. The decoder does not cast file bytes to C structs. It decodes fields, validates every instruction in ascending address order and fields in `opcode, a, b, c` order, and only then exposes a `RelProgram`. The in-memory struct sizes and offsets used by Assembly are asserted in `native/rel_vm.h`.

## Execution and errors

The loader rejects unknown opcodes, out-of-range registers and labels, invalid jump targets, nonzero reserved operands, malformed headers, truncation, and trailing data before execution. A jump target must be an existing instruction index. A fall-through PC equal to the instruction count is allowed and becomes `EXHAUSTED` on the next step.

Before a step fetches an instruction, the machine first checks whether PC is already past the program, then checks the instruction budget. Thus natural exhaustion takes precedence when both conditions coincide. The budget counts successfully executed instructions. An active step attempt increments `attempts`; successful instructions increment `executed` and `cost_steps`. `HALT` is successful execution. An active step at the end of the program produces terminal `EXHAUSTED`, not success.

Runtime errors are terminal. `OOM`, null `SET` base, invalid runtime entity, budget exhaustion, and an invalid opcode do not change PC, registers, entity count, relation cells, or execution cost counters. `status`, `error`, and `attempts` may change. A call made after any terminal status is idempotent and changes no state field.

The state counters are explicit: `searches` counts a successful `GET` or `SET` relation-cell access; `allocations` counts successful `NEW`; `relation_writes` counts successful `SET`, including deletion of an already empty cell. They are implementation costs for this fixed table, not asymptotic complexity claims.

## Independent implementations and evidence limits

`native/rel_vm.c` is the C17 reference implementation. `native/rel_vm.S` is GNU assembler, Intel syntax, System V AMD64. The assembly step uses no C helper and preserves the ABI's callee-saved registers. The C harness may decode bytecode, initialize states, call either step function, compare states, and report diagnostics.

The harness compares PC, all registers, entity identities/count, all relation cells, terminal status/error, attempts, executed count, budget, and cost counters after every step. Tests use independent arithmetic, direct CM2, and BFS reachability oracles. Agreement on the finite test set is not a proof of universal equivalence, correctness of the shared specification, or computational universality. The browser trace viewer displays harness JSON and does not execute REL.

AddressSanitizer and UndefinedBehaviorSanitizer instrument the C translation units. They do not instrument handwritten Assembly; ABI, preserved-register, address calculation, and stack behavior require separate review. The Assembly target is required only on Linux x86-64.
