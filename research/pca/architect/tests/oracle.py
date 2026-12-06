"""Independent oracle for P00/P01. Imports nothing from architect.

Brute force on scaled-down machines (byte-level placement, every changed-element subset,
every run offset) and exact rational closed forms for grid rows, written separately from
the model code.
"""
import math
from fractions import Fraction


def place(bank_bytes, block, meta):
    """Append (descriptor, block) records to a bank until the next record does not fit."""
    used = count = 0
    while used + meta + block <= bank_bytes:
        used += meta + block
        count += 1
    return count, bank_bytes - used


def blocks_hit(lo, hi, block, nblocks):
    """Blocks whose byte range intersects [lo, hi), found by scanning every block."""
    return sum(1 for b in range(nblocks) if b * block < hi and lo < (b + 1) * block)


def bernoulli_enumerated(nblocks, block, element, f):
    """Exact expected active blocks over every subset of changed elements."""
    span = nblocks * block
    elements = -(-span // element)
    expected = Fraction(0)
    for mask in range(1 << elements):
        chosen = [e for e in range(elements) if mask >> e & 1]
        p = f ** len(chosen) * (1 - f) ** (elements - len(chosen))
        active = sum(1 for b in range(nblocks)
                     if any(e * element < (b + 1) * block and b * block < (e + 1) * element for e in chosen))
        expected += p * active
    return expected


def run_bytes(span, element, f):
    return element * math.ceil(Fraction(span) * f / element)


def contiguous_enumerated(nblocks, block, element, f):
    """(run bytes, blocks at offset 0, maximum over every element-aligned offset)."""
    span = nblocks * block
    run = run_bytes(span, element, f)
    if run == 0:
        return 0, 0, 0
    counts = [blocks_hit(s, s + run, block, nblocks) for s in range(0, span - run + 1, element)]
    return run, counts[0], max(counts)


def contiguous_closed(nblocks, block, element, f):
    run = run_bytes(nblocks * block, element, f)
    if run == 0:
        return 0, 0, 0
    return run, math.ceil(Fraction(run, block)), min(nblocks, math.ceil(Fraction(run + block - element, block)))


def bernoulli_fraction_active(nblocks, block, element, f):
    """Per-block activation probability: exact Fraction for small exponents, libm otherwise."""
    k = block // element if block >= element else 1
    if f == 0 or f == 1:
        return Fraction(f)
    if k <= 64:
        return 1 - (1 - f) ** k
    return -math.expm1(k * math.log1p(-float(f)))


def id_width(nblocks):
    width = 1
    while (1 << width) < nblocks:
        width += 1
    return width


def references(meta, descriptor_bits, nblocks):
    spare = 8 * meta - descriptor_bits
    return None if spare < 0 else spare // id_width(nblocks)


def layout(mode, capacity, block, banks, meta):
    """Closed-form layout for the grid (no padding: payloads are multiples of blocks and banks)."""
    if mode == "equal_payload":
        n = capacity // block
        per_bank = n // banks
        physical = banks * per_bank * (block + meta)
        return {"blocks": n, "max_blocks_per_bank": per_bank, "payload_bytes": capacity, "physical_bytes": physical,
                "metadata_total_bytes": n * meta, "stranded_bytes": physical - capacity - n * meta,
                "overhead": Fraction(physical - capacity, capacity)}
    bank = capacity // banks
    if block + meta > bank:
        return None
    per_bank = bank // (block + meta)
    n = banks * per_bank
    return {"blocks": n, "max_blocks_per_bank": per_bank, "payload_bytes": n * block, "physical_bytes": capacity,
            "metadata_total_bytes": n * meta, "stranded_bytes": capacity - n * (block + meta),
            "overhead": Fraction(capacity - n * block, capacity)}


def pattern(lay, block, meta, engines_per_bank, banks, kind, element, f):
    n = lay["blocks"]
    if kind == "contiguous":
        changed, _, active = contiguous_closed(n, block, element, f)
        active = Fraction(active)
    else:
        active = n * bernoulli_fraction_active(n, block, element, f)
        changed = f * n * block
    engines = banks * engines_per_bank
    out = {"active": active, "touched_per_changed": active * (block + meta) / changed if changed else None,
           "critical_lb": (block + meta) * max(1, active / engines) if active else 0,
           "hotspot_ub": (block + meta) * math.ceil(Fraction(min(math.ceil(active), lay["max_blocks_per_bank"]), engines_per_bank))}
    return out


def dominated_by(a, b):
    """True if b dominates a (all objectives minimized)."""
    return all(y <= x for x, y in zip(a, b)) and a != b


def brute_front(points):
    unique = sorted(set(points))
    keep = {p for p in unique if not any(dominated_by(p, q) for q in unique)}
    return [i for i, p in enumerate(points) if p in keep]
