// X09 simulation top: the engine and two PicoRV32 configurations, each with its own memory bus.
// pf: ENABLE_FAST_MUL + BARREL_SHIFTER (stronger baseline). ps: ENABLE_MUL (serial multiplier), no barrel shifter.
module x09_top (
    input  wire clk, rst_n,
    input  wire gre_start,
    input  wire [31:0] b_rowptr, b_col, b_w, b_x, b_y, nrows,
    output wire gre_done,
    output wire        g_valid, input wire g_ready, output wire [31:0] g_addr, output wire [31:0] g_wdata, output wire [3:0] g_wstrb, input wire [31:0] g_rdata,
    output wire        f_valid, input wire f_ready, output wire [31:0] f_addr, output wire [31:0] f_wdata, output wire [3:0] f_wstrb, input wire [31:0] f_rdata, output wire f_instr, output wire f_trap,
    output wire        s_valid, input wire s_ready, output wire [31:0] s_addr, output wire [31:0] s_wdata, output wire [3:0] s_wstrb, input wire [31:0] s_rdata, output wire s_instr, output wire s_trap
);
    gre u_gre (.clk(clk), .rst_n(rst_n), .start(gre_start), .b_rowptr(b_rowptr), .b_col(b_col), .b_w(b_w), .b_x(b_x), .b_y(b_y), .nrows(nrows),
               .done(gre_done), .mem_valid(g_valid), .mem_ready(g_ready), .mem_addr(g_addr), .mem_wdata(g_wdata), .mem_wstrb(g_wstrb), .mem_rdata(g_rdata));
    picorv32 #(.ENABLE_COUNTERS(0), .ENABLE_COUNTERS64(0), .ENABLE_FAST_MUL(1), .BARREL_SHIFTER(1), .PROGADDR_RESET(32'h0000_0100), .ENABLE_IRQ(0), .CATCH_MISALIGN(0), .CATCH_ILLINSN(0))
      u_fast (.clk(clk), .resetn(rst_n), .trap(f_trap), .mem_valid(f_valid), .mem_instr(f_instr), .mem_ready(f_ready), .mem_addr(f_addr), .mem_wdata(f_wdata), .mem_wstrb(f_wstrb), .mem_rdata(f_rdata),
              .pcpi_wr(1'b0), .pcpi_rd(32'd0), .pcpi_wait(1'b0), .pcpi_ready(1'b0), .irq(32'd0));
    picorv32 #(.ENABLE_COUNTERS(0), .ENABLE_COUNTERS64(0), .ENABLE_MUL(1), .PROGADDR_RESET(32'h0000_0100), .ENABLE_IRQ(0), .CATCH_MISALIGN(0), .CATCH_ILLINSN(0))
      u_small (.clk(clk), .resetn(rst_n), .trap(s_trap), .mem_valid(s_valid), .mem_instr(s_instr), .mem_ready(s_ready), .mem_addr(s_addr), .mem_wdata(s_wdata), .mem_wstrb(s_wstrb), .mem_rdata(s_rdata),
              .pcpi_wr(1'b0), .pcpi_rd(32'd0), .pcpi_wait(1'b0), .pcpi_ready(1'b0), .irq(32'd0));
endmodule
