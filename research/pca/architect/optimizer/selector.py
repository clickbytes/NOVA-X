"""PCA P04 selector S1: nearest-neighbour block-size choice from sample features (integer arithmetic only). See P04_PROTOCOL.md."""


def feat_log8(num, den):
    """floor(8*log2(num/den)) for positive integers, exact."""
    return ((num ** 8) // (den ** 8)).bit_length() - 1 if num >= den else -((-(-(den ** 8) // (num ** 8)) - 1).bit_length())


def features(sample, k):
    runs = 1 + sum(1 for a, b in zip(sample, sample[1:]) if b != a + 1)
    return (feat_log8(k, 1), feat_log8(len(sample), runs))


def choose(table, x):
    """table: list of (features, G). Nearest by squared distance; ties to smaller G, then earlier row."""
    best = None
    for i, (f, G) in enumerate(table):
        dist = (f[0] - x[0]) ** 2 + (f[1] - x[1]) ** 2
        key = (dist, G, i)
        if best is None or key < best[0]:
            best = (key, G)
    return best[1]
