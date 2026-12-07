"""PCA P03 reference: discrete per-bank FIFO event simulation with charged costs. See P03_PROTOCOL.md."""
WORDS = 1 << 19
BANKS = 16
GS = (64, 256, 1024, 4096, 16384, 65536)
DESC = 8
BETA = 32
N_MSG = 6
SAMPLE = 512
RELAYOUT = -(-(WORDS * 8) // (BETA * BANKS))


def ceil_div(a, b):
    return -(-a // b)


def simulate(words, G, d, h):
    """words: iterable of changed word indices. Returns (active_blocks, makespan)."""
    per_block = d + 2 + ceil_div(DESC, BETA) + ceil_div(G, BETA) + N_MSG
    queues = [[] for _ in range(BANKS)]
    seen = set()
    host = 0
    for w in sorted(words):
        j = (w * 8) // G
        if j in seen:
            continue
        seen.add(j)
        host += h
        queues[j % BANKS].append(per_block)
    bank_clock = [0] * BANKS
    for b in range(BANKS):
        while queues[b]:
            bank_clock[b] += queues[b].pop(0)
    return len(seen), max(host, max(bank_clock))
