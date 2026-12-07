// PCA P05: single-block executor of pca-microcode-0.1-sub1 (READ_LOCAL, WRITE_LOCAL, ADD, CMP, END). One op per clock.
// op[14:12]: 0 END, 1 READ_LOCAL rd,w; 2 WRITE_LOCAL w,rs; 3 ADD rd,ra,rb; 4 CMP rd,ra,rb. f1=op[11:8], f2=op[7:4], f3=op[3:0].
module bank_exec (
    input  wire         clk,
    input  wire         rst_n,
    input  wire         start,
    input  wire [31:0]  payload,
    input  wire [6:0]   budget,
    input  wire [4:0]   prog_len,
    input  wire [255:0] prog,
    input  wire [255:0] words_in,
    output reg          done,
    output reg  [2:0]   outcome,   // 0 COMMIT, 1 E-BUDGET, 2 E-NO-END, 3 E-RANGE
    output reg  [255:0] words_out,
    output reg          wrote_o,
    output reg  [7:0]   steps_o
);
    reg busy; reg [4:0] pc; reg [7:0] steps; reg [1:0] z; reg wrote;
    reg [31:0] r0, r1, r2, r3; reg [255:0] work; reg [255:0] orig; reg [6:0] bud; reg [4:0] len; reg [255:0] pr;
    wire [15:0] ins = pr[{pc[3:0], 4'b0000} +: 16];
    wire [2:0] opc = ins[14:12]; wire [3:0] f1 = ins[11:8], f2 = ins[7:4], f3 = ins[3:0];
    function [31:0] rd(input [1:0] i, input [31:0] a, input [31:0] b, input [31:0] c, input [31:0] d);
        case (i) 2'd0: rd = a; 2'd1: rd = b; 2'd2: rd = c; default: rd = d; endcase
    endfunction
    wire [31:0] va = rd(f2[1:0], r0, r1, r2, r3);
    wire [31:0] vb = rd(f3[1:0], r0, r1, r2, r3);
    wire [31:0] vs = rd(f2[1:0], r0, r1, r2, r3);   // WRITE_LOCAL source register
    wire [31:0] wsel = work[{f2[2:0], 5'b00000} +: 32];
    wire [1:0] cmp_z = {1'b0, va > vb} + {1'b0, va != vb};
    wire [31:0] add_s = va + vb;
    task setreg(input [1:0] i, input [31:0] v);
        case (i) 2'd0: r0 <= v; 2'd1: r1 <= v; 2'd2: r2 <= v; default: r3 <= v; endcase
    endtask
    task finish(input [2:0] o, input [7:0] s, input [255:0] w, input wr);
        begin busy <= 1'b0; done <= 1'b1; outcome <= o; steps_o <= s; words_out <= w; wrote_o <= (o == 3'd0) & wr; end
    endtask
    always @(posedge clk) begin
        if (!rst_n) begin busy <= 1'b0; done <= 1'b0; outcome <= 3'd0; words_out <= 256'd0; wrote_o <= 1'b0; steps_o <= 8'd0; end
        else if (start && !busy) begin
            busy <= 1'b1; done <= 1'b0; pc <= 5'd0; steps <= 8'd0; z <= 2'd0; wrote <= 1'b0;
            r0 <= payload; r1 <= 32'd0; r2 <= 32'd0; r3 <= 32'd0; work <= words_in; orig <= words_in; bud <= budget; len <= prog_len; pr <= prog;
        end else if (busy) begin
            if (pc >= len) finish(3'd2, steps, orig, wrote);
            else if ({2'b00, pc} + 7'd1 > bud) finish(3'd1, steps, orig, wrote);
            else begin
                steps <= steps + 8'd1; pc <= pc + 5'd1;
                case (opc)
                    3'd0: finish(3'd0, steps + 8'd1, work, wrote);
                    3'd1: if (f2 >= 4'd8) finish(3'd3, steps + 8'd1, orig, wrote);
                          else setreg(f1[1:0], work[{f2[2:0], 5'b00000} +: 32]);
                    3'd2: if (f1 >= 4'd8) finish(3'd3, steps + 8'd1, orig, wrote);
                          else begin work[{f1[2:0], 5'b00000} +: 32] <= vs; wrote <= 1'b1; end
                    3'd3: setreg(f1[1:0], add_s);
                    3'd4: begin setreg(f1[1:0], {30'd0, cmp_z}); z <= cmp_z; end
                    default: finish(3'd2, steps + 8'd1, orig, wrote);
                endcase
            end
        end else done <= done;
    end
endmodule
