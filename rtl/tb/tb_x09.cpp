// X09 testbench: gather-reduce engine vs two PicoRV32 configurations on identical matrices and an identical
// bus model (one non-pipelined access at a time, ready one cycle after valid), checked against a C++ oracle.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <vector>
#include <string>
#include "Vx09_top.h"
#include "spmv_rv32.h"

static uint64_t splitmix64(uint64_t *x) {
    uint64_t z = (*x += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; return z ^ (z >> 31);
}
struct Csr { std::vector<uint32_t> rowptr, col, w, x; uint32_t rows; };
enum { FAM_RANDOM, FAM_STENCIL, FAM_DENSE, FAM_BOOL, FAM_EDGE, NFAM };
static const char *FAM[NFAM] = {"random_sparse", "tridiagonal_stencil", "dense_rows", "boolean_graph_step", "edge_cases"};

static Csr make(int fam, uint64_t *r) {
    Csr m; auto rnd = [&](uint32_t n) { return (uint32_t)(splitmix64(r) % n); };
    uint32_t rows = 1, cols = 1;
    m.rowptr.push_back(0);
    auto addrow = [&](const std::vector<uint32_t> &cs, bool boolw) {
        for (uint32_t c : cs) { m.col.push_back(c); m.w.push_back(boolw ? 1u : (uint32_t)splitmix64(r)); }
        m.rowptr.push_back((uint32_t)m.col.size());
    };
    if (fam == FAM_RANDOM) {
        rows = 1 + rnd(24); cols = 1 + rnd(24); static const int dens[5] = {0, 10, 30, 60, 100}; int d = dens[rnd(5)];
        for (uint32_t i = 0; i < rows; i++) { std::vector<uint32_t> cs; for (uint32_t j = 0; j < cols; j++) if ((int)rnd(100) < d) cs.push_back(j); addrow(cs, false); }
    } else if (fam == FAM_STENCIL) {
        rows = cols = 1 + rnd(32);
        for (uint32_t i = 0; i < rows; i++) { std::vector<uint32_t> cs; if (i > 0) cs.push_back(i - 1); cs.push_back(i); if (i + 1 < rows) cs.push_back(i + 1); addrow(cs, false); }
    } else if (fam == FAM_DENSE) {
        rows = 1 + rnd(16); cols = 1 + rnd(16);
        for (uint32_t i = 0; i < rows; i++) { std::vector<uint32_t> cs; for (uint32_t j = 0; j < cols; j++) cs.push_back(j); addrow(cs, false); }
    } else if (fam == FAM_BOOL) {
        rows = cols = 1 + rnd(32);
        for (uint32_t i = 0; i < rows; i++) { std::vector<uint32_t> cs; for (uint32_t j = 0; j < cols; j++) if (j == i || rnd(100) < 10) cs.push_back(j); addrow(cs, true); }
    } else { // edge cases: empty rows, one row, one column, repeated column in a row
        rows = 1 + rnd(6); cols = 1 + rnd(3);
        for (uint32_t i = 0; i < rows; i++) { std::vector<uint32_t> cs; uint32_t n = rnd(4) == 0 ? 0 : rnd(5); for (uint32_t t = 0; t < n; t++) cs.push_back(rnd(cols)); addrow(cs, false); }
    }
    m.rows = rows;
    for (uint32_t j = 0; j < cols; j++) m.x.push_back(fam == FAM_BOOL ? rnd(2) : (uint32_t)splitmix64(r));
    return m;
}
static std::vector<uint32_t> oracle(const Csr &m) {
    std::vector<uint32_t> y(m.rows, 0);
    for (uint32_t i = 0; i < m.rows; i++) { uint32_t a = 0; for (uint32_t k = m.rowptr[i]; k < m.rowptr[i + 1]; k++) a += m.w[k] * m.x[m.col[k]]; y[i] = a; }
    return y;
}

static const uint32_t MEMW = 1u << 16, PARAM = 0, PROG = 0x100, RP = 0x1000;
struct Layout { uint32_t rp, col, w, x, y; };
static Layout image(const Csr &m, std::vector<uint32_t> &mem) {
    std::fill(mem.begin(), mem.end(), 0);
    Layout L; L.rp = RP; L.col = L.rp + 4 * (uint32_t)m.rowptr.size(); L.w = L.col + 4 * (uint32_t)(m.col.size() + 1);
    L.x = L.w + 4 * (uint32_t)(m.w.size() + 1); L.y = L.x + 4 * (uint32_t)m.x.size();
    for (size_t i = 0; i < m.rowptr.size(); i++) mem[L.rp / 4 + i] = m.rowptr[i];
    for (size_t i = 0; i < m.col.size(); i++) { mem[L.col / 4 + i] = m.col[i]; mem[L.w / 4 + i] = m.w[i]; }
    for (size_t i = 0; i < m.x.size(); i++) mem[L.x / 4 + i] = m.x[i];
    mem[0] = L.rp; mem[1] = L.col; mem[2] = L.w; mem[3] = L.x; mem[4] = L.y; mem[5] = m.rows;
    for (size_t i = 0; i < sizeof(spmv_rv32) / 4; i++) mem[PROG / 4 + i] = spmv_rv32[i];
    return L;
}

struct Bus { bool ready = false; uint32_t rdata = 0; };
struct Res { uint64_t cycles = 0, transfers = 0, fetches = 0; bool finished = false, correct = false; };
// kind 0 = engine, 1 = pico fast, 2 = pico small
static bool g_harvard = false; // zero-wait instruction port for the PicoRV32 configurations (X10 sensitivity)
static Res run(Vx09_top &t, int kind, const Csr &m, const std::vector<uint32_t> &img, const Layout &L, const std::vector<uint32_t> &want) {
    std::vector<uint32_t> mem = img; Bus bus; Res r;
    t.clk = 0; t.rst_n = 0; t.gre_start = 0; t.g_ready = t.f_ready = t.s_ready = 0; t.g_rdata = t.f_rdata = t.s_rdata = 0;
    t.b_rowptr = L.rp; t.b_col = L.col; t.b_w = L.w; t.b_x = L.x; t.b_y = L.y; t.nrows = m.rows;
    for (int i = 0; i < 4; i++) { t.clk = 0; t.eval(); t.clk = 1; t.eval(); }
    t.clk = 0; t.rst_n = 1; t.eval();
    const uint64_t guard = 4000000;
    // the host writes the six descriptor registers of the engine before start; charged as 6 cycles
    if (kind == 0) { r.cycles += 6; t.gre_start = 1; }
    for (uint64_t c = 0; c < guard; c++) {
        bool valid, instr = false, wr; uint32_t addr, wdata; uint32_t wstrb; bool fin;
        if (kind == 0) { valid = t.g_valid; addr = t.g_addr; wdata = t.g_wdata; wstrb = t.g_wstrb; fin = t.gre_done; }
        else if (kind == 1) { valid = t.f_valid; addr = t.f_addr; wdata = t.f_wdata; wstrb = t.f_wstrb; instr = t.f_instr; fin = t.f_trap; }
        else { valid = t.s_valid; addr = t.s_addr; wdata = t.s_wdata; wstrb = t.s_wstrb; instr = t.s_instr; fin = t.s_trap; }
        wr = wstrb != 0;
        if (fin) { r.finished = true; break; }
        // memory model: ready one cycle after valid; one transfer per ready pulse
        bool instant = g_harvard && kind > 0 && valid && instr && !bus.ready;
        if (instant) { uint32_t w = (addr >> 2) & (MEMW - 1); if (kind == 1) { t.f_ready = 1; t.f_rdata = mem[w]; } else { t.s_ready = 1; t.s_rdata = mem[w]; } t.eval(); r.transfers++; r.fetches++; }
        bool nready = valid && !bus.ready && !instant; uint32_t nrdata = bus.rdata;
        if (valid && bus.ready) { r.transfers++; if (instr) r.fetches++; }
        if (nready) { uint32_t w = (addr >> 2) & (MEMW - 1); nrdata = mem[w]; }
        if (valid && bus.ready && wr) { uint32_t w = (addr >> 2) & (MEMW - 1); for (int b = 0; b < 4; b++) if (wstrb & (1u << b)) mem[w] = (mem[w] & ~(0xFFu << (8 * b))) | (wdata & (0xFFu << (8 * b))); }
        t.clk = 1; t.eval(); t.clk = 0;
        bus.ready = nready; bus.rdata = nrdata;
        if (kind == 0) { t.g_ready = bus.ready; t.g_rdata = bus.rdata; t.gre_start = 0; } else if (kind == 1) { t.f_ready = bus.ready; t.f_rdata = bus.rdata; } else { t.s_ready = bus.ready; t.s_rdata = bus.rdata; }
        t.eval(); r.cycles++;
    }
    r.correct = r.finished;
    for (uint32_t i = 0; i < m.rows && r.correct; i++) if (mem[L.y / 4 + i] != want[i]) r.correct = false;
    return r;
}

int main(int argc, char **argv) {
    int per_family = 100; for (int i = 1; i < argc; i++) { if (!strcmp(argv[i], "--per-family") && i + 1 < argc) per_family = atoi(argv[++i]); if (!strcmp(argv[i], "--harvard")) g_harvard = true; }
    Vx09_top t; uint64_t rng = 20261206ull ^ 0x09; std::vector<uint32_t> mem(MEMW);
    uint64_t cyc[NFAM][3] = {}, trn[NFAM][3] = {}, fet[NFAM][3] = {}, nnz[NFAM] = {}, rowsum[NFAM] = {}, mats[NFAM] = {}; uint64_t bad[3] = {}, unfinished[3] = {};
    uint64_t min_ratio_f = ~0ull, max_ratio_f_num = 0; double minr = 1e9, maxr = 0; char first_bad[96] = "";
    for (int f = 0; f < NFAM; f++) for (int n = 0; n < per_family; n++) {
        Csr m = make(f, &rng); auto want = oracle(m); Layout L = image(m, mem);
        for (int k = 0; k < 3; k++) {
            Res r = run(t, k, m, mem, L, want);
            if (!r.finished) unfinished[k]++;
            if (!r.correct) { bad[k]++; if (!first_bad[0]) snprintf(first_bad, sizeof first_bad, "%s #%d dut %d", FAM[f], n, k); }
            cyc[f][k] += r.cycles; trn[f][k] += r.transfers; fet[f][k] += r.fetches;
            static uint64_t lastg; if (k == 0) lastg = r.cycles; if (k == 1 && lastg) { double q = (double)r.cycles / lastg; if (q < minr) minr = q; if (q > maxr) maxr = q; }
        }
        nnz[f] += m.col.size(); rowsum[f] += m.rows; mats[f]++;
    }
    (void)min_ratio_f; (void)max_ratio_f_num;
    printf("{\n  \"gate\": \"X09\",\n  \"instruction_port\": \"%s\",\n  \"matrices_per_family\": %d,\n  \"wrong_results\": {\"gre\": %llu, \"pico_fast\": %llu, \"pico_small\": %llu},\n  \"unfinished\": {\"gre\": %llu, \"pico_fast\": %llu, \"pico_small\": %llu},\n",
           g_harvard ? "zero-wait separate" : "shared bus", per_family, (unsigned long long)bad[0], (unsigned long long)bad[1], (unsigned long long)bad[2], (unsigned long long)unfinished[0], (unsigned long long)unfinished[1], (unsigned long long)unfinished[2]);
    printf("  \"per_matrix_ratio_pico_fast_over_gre\": {\"min\": %.3f, \"max\": %.3f},\n  \"families\": {\n", minr, maxr);
    uint64_t tc[3] = {}, tn = 0;
    for (int f = 0; f < NFAM; f++) {
        for (int k = 0; k < 3; k++) tc[k] += cyc[f][k]; tn += nnz[f];
        printf("    \"%s\": {\"matrices\": %llu, \"rows\": %llu, \"nonzeros\": %llu, \"cycles\": {\"gre\": %llu, \"pico_fast\": %llu, \"pico_small\": %llu}, \"bus_transfers\": {\"gre\": %llu, \"pico_fast\": %llu, \"pico_small\": %llu}, \"instruction_fetches\": {\"pico_fast\": %llu, \"pico_small\": %llu}, \"ratio_fast_over_gre\": %.3f, \"ratio_small_over_gre\": %.3f}%s\n",
               FAM[f], (unsigned long long)mats[f], (unsigned long long)rowsum[f], (unsigned long long)nnz[f], (unsigned long long)cyc[f][0], (unsigned long long)cyc[f][1], (unsigned long long)cyc[f][2],
               (unsigned long long)trn[f][0], (unsigned long long)trn[f][1], (unsigned long long)trn[f][2], (unsigned long long)fet[f][1], (unsigned long long)fet[f][2],
               (double)cyc[f][1] / cyc[f][0], (double)cyc[f][2] / cyc[f][0], f + 1 < NFAM ? "," : "");
    }
    printf("  },\n  \"total_cycles\": {\"gre\": %llu, \"pico_fast\": %llu, \"pico_small\": %llu},\n  \"total_ratio_fast_over_gre\": %.3f,\n  \"total_ratio_small_over_gre\": %.3f,\n  \"total_nonzeros\": %llu,\n  \"first_failure\": \"%s\"\n}\n",
           (unsigned long long)tc[0], (unsigned long long)tc[1], (unsigned long long)tc[2], (double)tc[1] / tc[0], (double)tc[2] / tc[0], (unsigned long long)tn, first_bad);
    return (bad[0] || bad[1] || bad[2] || unfinished[0] || unfinished[1] || unfinished[2]) ? 1 : 0;
}
