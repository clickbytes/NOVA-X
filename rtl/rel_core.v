// X08: strict ASM-002 core. One REL step per clock when `step` is high.
// Reference semantics: docs/REL_VM_ASM002.md and native/rel_vm.c (rel_step_c).
// Scope: decoder-valid instructions (registers < 16, labels < 4); opcodes outside 1..6 fail with BAD_OPCODE.
// Widths: registers 32 bits and counters 64 bits as in the reference; relation cells and the entity
// count are 6 bits because every stored value is <= 32 (SET checks target <= entity_count <= 32).
module rel_core (
    input  wire         clk,
    input  wire         rst_n,        // synchronous, active low: zero state, budget 0
    input  wire         load,         // synchronous: zero state, budget := budget_in
    input  wire [63:0]  budget_in,
    input  wire         step,
    input  wire [31:0]  prog_count,   // number of instructions in the program
    input  wire [127:0] instr,        // {c, b, a, opcode}, 32 bits each, fetched at pc by the environment
    output wire [31:0]  pc_o,
    output wire [1:0]   status_o,
    output wire [2:0]   error_o
);
    localparam [1:0] RUNNING = 2'd0, HALTED = 2'd1, EXHAUSTED = 2'd2, FAILED = 2'd3;
    localparam [2:0] E_NONE = 3'd0, E_BUDGET = 3'd1, E_OOM = 3'd2, E_NULL = 3'd3, E_ENTITY = 3'd4, E_OPCODE = 3'd5;

    reg [31:0] pc            /* verilator public_flat_rw */;
    reg [1:0]  status        /* verilator public_flat_rw */;
    reg [2:0]  error         /* verilator public_flat_rw */;
    reg [63:0] attempts      /* verilator public_flat_rw */;
    reg [63:0] executed      /* verilator public_flat_rw */;
    reg [63:0] budget        /* verilator public_flat_rw */;
    reg [63:0] cost_steps    /* verilator public_flat_rw */;
    reg [63:0] searches      /* verilator public_flat_rw */;
    reg [63:0] allocations   /* verilator public_flat_rw */;
    reg [63:0] relation_writes /* verilator public_flat_rw */;
    reg [5:0]  entity_count  /* verilator public_flat_rw */;
    reg [31:0] regs [0:15]   /* verilator public_flat_rw */;
    reg [5:0]  rel  [0:127]  /* verilator public_flat_rw */;

    assign pc_o = pc;
    assign status_o = status;
    assign error_o = error;

    wire [31:0] opcode = instr[31:0];
    wire [31:0] fa = instr[63:32];
    wire [31:0] fb = instr[95:64];
    wire [31:0] fc = instr[127:96];
    wire [3:0]  ia = fa[3:0];
    wire [3:0]  ib = fb[3:0];
    wire [3:0]  ic = fc[3:0];
    wire [31:0] ec = {26'd0, entity_count};

    // Operand reads observe the pre-write state (nonblocking updates below).
    wire [31:0] reg_a = regs[ia];
    wire [31:0] reg_b = regs[ib];
    wire [31:0] reg_c = regs[ic];
    wire [4:0]  get_slot = reg_b[4:0] - 5'd1;
    wire [4:0]  set_slot = reg_a[4:0] - 5'd1;
    wire [6:0]  get_idx = {get_slot, fc[1:0]};
    wire [6:0]  set_idx = {set_slot, fb[1:0]};
    wire [5:0]  get_val = (reg_b == 32'd0) ? 6'd0 : rel[get_idx];

    integer k;
    always @(posedge clk) begin
        if (!rst_n || load) begin
            pc <= 32'd0; status <= RUNNING; error <= E_NONE;
            attempts <= 64'd0; executed <= 64'd0; cost_steps <= 64'd0;
            searches <= 64'd0; allocations <= 64'd0; relation_writes <= 64'd0;
            budget <= rst_n ? budget_in : 64'd0;
            entity_count <= 6'd0;
            for (k = 0; k < 16; k = k + 1) regs[k] <= 32'd0;
            for (k = 0; k < 128; k = k + 1) rel[k] <= 6'd0;
        end else if (step && status == RUNNING) begin
            attempts <= attempts + 64'd1;
            if (pc >= prog_count) begin
                status <= EXHAUSTED;
            end else if (executed >= budget) begin
                status <= FAILED; error <= E_BUDGET;
            end else begin
                case (opcode)
                    32'd1: begin // NEW
                        if (entity_count >= 6'd32) begin
                            status <= FAILED; error <= E_OOM;
                        end else begin
                            entity_count <= entity_count + 6'd1;
                            if (ia != 4'd0) regs[ia] <= ec + 32'd1;
                            allocations <= allocations + 64'd1;
                            pc <= pc + 32'd1; executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;
                        end
                    end
                    32'd2: begin // GET
                        if (reg_b > ec) begin
                            status <= FAILED; error <= E_ENTITY;
                        end else begin
                            if (ia != 4'd0) regs[ia] <= {26'd0, get_val};
                            searches <= searches + 64'd1;
                            pc <= pc + 32'd1; executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;
                        end
                    end
                    32'd3: begin // SET
                        if (reg_a == 32'd0) begin
                            status <= FAILED; error <= E_NULL;
                        end else if (reg_a > ec || reg_c > ec) begin
                            status <= FAILED; error <= E_ENTITY;
                        end else begin
                            rel[set_idx] <= reg_c[5:0];
                            searches <= searches + 64'd1;
                            relation_writes <= relation_writes + 64'd1;
                            pc <= pc + 32'd1; executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;
                        end
                    end
                    32'd4: begin // COPY
                        if (ia != 4'd0) regs[ia] <= reg_b;
                        pc <= pc + 32'd1; executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;
                    end
                    32'd5: begin // JEQ
                        pc <= (reg_a == reg_b) ? fc : pc + 32'd1;
                        executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;
                    end
                    32'd6: begin // HALT
                        status <= HALTED;
                        pc <= pc + 32'd1; executed <= executed + 64'd1; cost_steps <= cost_steps + 64'd1;
                    end
                    default: begin
                        status <= FAILED; error <= E_OPCODE;
                    end
                endcase
            end
        end
    end

`ifdef FORMAL
    // ---- Formal properties (SymbiYosys). Not part of the synthesized core. ----
    reg f_init = 1'b1;
    always @(posedge clk) f_init <= 1'b0;
    always @* if (f_init) assume(!rst_n);              // start from reset

    // Environment: decoder-valid instructions (loader contract), program length stable, counters do not wrap.
    always @* if (!f_init && opcode >= 32'd1 && opcode <= 32'd6) begin
        case (opcode)
            32'd1: assume(fa < 32'd16 && fb == 32'd0 && fc == 32'd0);
            32'd2: assume(fa < 32'd16 && fb < 32'd16 && fc < 32'd4);
            32'd3: assume(fa < 32'd16 && fb < 32'd4 && fc < 32'd16);
            32'd4: assume(fa < 32'd16 && fb < 32'd16 && fc == 32'd0);
            32'd5: assume(fa < 32'd16 && fb < 32'd16 && fc < prog_count);
            default: assume(fa == 32'd0 && fb == 32'd0 && fc == 32'd0);
        endcase
    end
    always @* assume(attempts < 64'h4000_0000_0000_0000);

    // Previous-cycle shadows.
    reg [31:0] p_pc, p_prog; reg [1:0] p_status; reg [2:0] p_error; reg [5:0] p_ec;
    reg [63:0] p_attempts, p_executed, p_budget, p_cost, p_search, p_alloc, p_rw;
    reg [31:0] p_regs [0:15]; reg [5:0] p_rel [0:127]; reg p_step, p_rst_n, p_load;
    integer fi;
    always @(posedge clk) begin
        p_pc <= pc; p_prog <= prog_count; p_status <= status; p_error <= error; p_ec <= entity_count;
        p_attempts <= attempts; p_executed <= executed; p_budget <= budget; p_cost <= cost_steps;
        p_search <= searches; p_alloc <= allocations; p_rw <= relation_writes;
        p_step <= step; p_rst_n <= rst_n; p_load <= load;
        for (fi = 0; fi < 16; fi = fi + 1) p_regs[fi] <= regs[fi];
        for (fi = 0; fi < 128; fi = fi + 1) p_rel[fi] <= rel[fi];
    end
    always @(posedge clk) if (!f_init) assume(prog_count == p_prog);

    // Invariants from reset.
    integer fj;
    always @* if (!f_init) begin
        assert(regs[0] == 32'd0);                          // R0 is immutable
        assert(entity_count <= 6'd32);
        assert(executed <= budget);
        assert(cost_steps == executed);
        assert(attempts >= executed);
        assert(searches <= executed);
        assert(allocations <= executed);
        assert(relation_writes <= searches);
        assert((status == FAILED) == (error != E_NONE));
        assert(error != E_ENTITY);                         // unreachable from reset with decoder-valid programs
        for (fj = 0; fj < 16; fj = fj + 1) assert(regs[fj] <= {26'd0, entity_count});
        for (fj = 0; fj < 128; fj = fj + 1) assert(rel[fj] <= entity_count);
    end

    // Transition properties.
    reg f_same;
    always @* begin
        f_same = (pc == p_pc) && (status == p_status) && (error == p_error) && (entity_count == p_ec)
              && (attempts == p_attempts) && (executed == p_executed) && (budget == p_budget)
              && (cost_steps == p_cost) && (searches == p_search) && (allocations == p_alloc)
              && (relation_writes == p_rw);
        for (fj = 0; fj < 16; fj = fj + 1) f_same = f_same && (regs[fj] == p_regs[fj]);
        for (fj = 0; fj < 128; fj = fj + 1) f_same = f_same && (rel[fj] == p_rel[fj]);
    end
    reg f_data_same;
    always @* begin
        f_data_same = (pc == p_pc) && (entity_count == p_ec) && (executed == p_executed) && (budget == p_budget)
              && (cost_steps == p_cost) && (searches == p_search) && (allocations == p_alloc)
              && (relation_writes == p_rw);
        for (fj = 0; fj < 16; fj = fj + 1) f_data_same = f_data_same && (regs[fj] == p_regs[fj]);
        for (fj = 0; fj < 128; fj = fj + 1) f_data_same = f_data_same && (rel[fj] == p_rel[fj]);
    end
    always @(posedge clk) if (!f_init && p_rst_n && !p_load) begin
        // A terminal state, or a cycle without `step`, changes nothing (idempotent terminal calls).
        if (p_status != RUNNING || !p_step) assert(f_same);
        // Natural exhaustion takes precedence over the budget check and executes nothing.
        if (p_step && p_status == RUNNING && p_pc >= p_prog)
            assert(status == EXHAUSTED && error == E_NONE && executed == p_executed && pc == p_pc);
        // Budget failure only when the budget is spent and the program is not exhausted.
        if (p_step && p_status == RUNNING && status == FAILED && error == E_BUDGET)
            assert(p_executed >= p_budget && p_pc < p_prog);
        // Runtime errors are transactional: only attempts, status and error change.
        if (p_step && p_status == RUNNING && status == FAILED)
            assert(f_data_same && attempts == p_attempts + 64'd1);
        // Every attempted active step counts once.
        if (p_step && p_status == RUNNING) assert(attempts == p_attempts + 64'd1);
        // A successful step executes exactly one instruction.
        if (p_step && p_status == RUNNING && status != FAILED && p_pc < p_prog)
            assert(executed == p_executed + 64'd1 && cost_steps == p_cost + 64'd1);
    end

    // Reachability sanity checks (cover mode).
    always @(posedge clk) if (!f_init) begin
        cover(status == HALTED);
        cover(status == EXHAUSTED);
        cover(status == FAILED && error == E_OOM);
        cover(status == FAILED && error == E_NULL);
        cover(status == FAILED && error == E_BUDGET);
        cover(status == FAILED && error == E_OPCODE);
        cover(entity_count == 6'd2 && rel[0] != 6'd0);
    end
`endif
endmodule
