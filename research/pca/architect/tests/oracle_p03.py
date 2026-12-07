"""PCA P03 independent oracle: closed form from per-bank block counts. Imports nothing from the reference."""
from itertools import groupby


def oracle(words, G, d, h):
    ws = sorted(set(words))
    blocks = [k for k, _ in groupby(w * 8 // G for w in ws)]
    n = len(blocks)
    counts = [0] * 16
    for j in blocks:
        counts[j % 16] += 1
    c = d + 2 + (8 + 31) // 32 + (G + 31) // 32 + 6
    return n, max(h * n, c * max(counts) if counts else 0)
