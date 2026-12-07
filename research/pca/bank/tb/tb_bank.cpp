// Reads vectors on stdin: budget len payload prog[16 x hex16] words[8 x hex32]; prints: outcome steps wrote words[8].
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include "Vbank_exec.h"
int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    Vbank_exec *d = new Vbank_exec;
    auto tick = [&]() { d->clk = 0; d->eval(); d->clk = 1; d->eval(); };
    d->rst_n = 0; d->start = 0; tick(); tick(); d->rst_n = 1; tick();
    unsigned budget, len; unsigned payload;
    while (scanf("%u %u %x", &budget, &len, &payload) == 3) {
        uint16_t prog[16]; uint32_t words[8];
        for (int i = 0; i < 16; i++) { unsigned x; scanf("%x", &x); prog[i] = x; }
        for (int i = 0; i < 8; i++) { unsigned x; scanf("%x", &x); words[i] = x; }
        d->budget = budget; d->prog_len = len; d->payload = payload;
        for (int i = 0; i < 8; i++) d->prog[i] = 0;
        for (int i = 0; i < 16; i++) d->prog[i / 2] |= (uint32_t)prog[i] << (16 * (i % 2));
        for (int i = 0; i < 8; i++) d->words_in[i] = words[i];
        d->start = 1; tick(); d->start = 0;
        int guard = 0;
        do { tick(); } while (!d->done && ++guard < 100);
        if (!d->done) { printf("HANG\n"); continue; }
        printf("%u %u %u", (unsigned)d->outcome, (unsigned)d->steps_o, (unsigned)d->wrote_o);
        for (int i = 0; i < 8; i++) printf(" %u", (unsigned)d->words_out[i]);
        printf("\n");
    }
    delete d; return 0;
}
