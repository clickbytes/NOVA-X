// X09: gather-reduce engine (GRE). Computes y[i] = sum_{k=rowptr[i]}^{rowptr[i+1]-1} w[k] * x[col[k]] (mod 2^32)
// for i < nrows. Word-index arrays rowptr/col/w/x/y live in one 32-bit memory, byte base + 4*index.
// The bus is the PicoRV32 native valid/ready interface with one non-pipelined access at a time, so the
// memory interface is matched with the conventional baseline. Descriptor registers are written by the host
// (6 cycles, charged by the testbench). There is no instruction fetch: the loop nest is the hardware.
module gre (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        start,
    input  wire [31:0] b_rowptr, b_col, b_w, b_x, b_y, nrows,
    output wire        done,
    output wire        mem_valid,
    input  wire        mem_ready,
    output reg  [31:0] mem_addr,
    output reg  [31:0] mem_wdata,
    output wire [3:0]  mem_wstrb,
    input  wire [31:0] mem_rdata
);
    localparam [3:0] S_IDLE = 0, S_RP0 = 1, S_RP = 2, S_CHK = 3, S_COL = 4, S_W = 5, S_X = 6, S_WY = 7, S_DONE = 8;
    reg [3:0]  st;
    reg [31:0] row, k, kend, acc, colv, wv;

    assign done = (st == S_DONE);
    assign mem_valid = (st == S_RP0) || (st == S_RP) || (st == S_COL) || (st == S_W) || (st == S_X) || (st == S_WY);
    assign mem_wstrb = (st == S_WY) ? 4'hF : 4'h0;

    always @* begin
        mem_addr = 32'd0; mem_wdata = acc;
        case (st)
            S_RP0: mem_addr = b_rowptr;
            S_RP:  mem_addr = b_rowptr + ((row + 32'd1) << 2);
            S_COL: mem_addr = b_col + (k << 2);
            S_W:   mem_addr = b_w + (k << 2);
            S_X:   mem_addr = b_x + (colv << 2);
            S_WY:  mem_addr = b_y + (row << 2);
            default: ;
        endcase
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            st <= S_IDLE; row <= 32'd0; k <= 32'd0; kend <= 32'd0; acc <= 32'd0; colv <= 32'd0; wv <= 32'd0;
        end else begin
            case (st)
                S_IDLE: if (start) begin row <= 32'd0; st <= (nrows == 32'd0) ? S_DONE : S_RP0; end
                S_RP0: if (mem_ready) begin k <= mem_rdata; st <= S_RP; end
                S_RP:  if (mem_ready) begin kend <= mem_rdata; acc <= 32'd0; st <= S_CHK; end
                S_CHK: st <= (k == kend) ? S_WY : S_COL;
                S_COL: if (mem_ready) begin colv <= mem_rdata; st <= S_W; end
                S_W:   if (mem_ready) begin wv <= mem_rdata; st <= S_X; end
                S_X:   if (mem_ready) begin acc <= acc + wv * mem_rdata; k <= k + 32'd1; st <= S_CHK; end
                S_WY:  if (mem_ready) begin
                    row <= row + 32'd1;
                    st <= (row + 32'd1 == nrows) ? S_DONE : S_RP;
                end
                default: ;
            endcase
        end
    end
endmodule
