"""P01: analytical active-memory counting model.

Counts blocks, bytes and engines only. No time, energy, area or cycle is inferred.
Floating-point values use only IEEE-754 +, -, *, / and int-to-float conversion
(no libm transcendental functions), so results are bit-identical across platforms.

Declared assumptions (P00_P01_PROTOCOL.md): metadata is co-located in the owning
bank; blocks do not span banks; an activation touches its block and descriptor once
(lower bound: no dispatch, queue, message or write-back cost); workloads are a single
contiguous run at the worst element-aligned offset or independent Bernoulli elements.
"""
from math import ceil


def ceil_div(a, b):
    return -(-a // b)


def ipow(x, n):
    """x**n for float x and integer n >= 0 by repeated squaring (deterministic)."""
    result = 1.0
    while n:
        if n & 1:
            result *= x
        x *= x
        n >>= 1
    return result


def equal_payload_capacity(payload, gl, banks, md):
    """Smallest equal-bank physical capacity holding `payload` in blocks of gl with md metadata each."""
    return banks * ceil_div(ceil_div(payload, gl), banks) * (gl + md)


def _nested(gl, element):
    if gl % element and element % gl:
        raise ValueError("block and element sizes must nest")


def bernoulli_active(blocks, gl, element, num, den):
    """Expected active blocks when each aligned element is changed independently with probability num/den."""
    _nested(gl, element)
    if num == 0:
        return 0.0
    k = gl // element if gl >= element else 1
    if k == 1:
        # Exact rational N*f, correctly rounded once; 1 - (den-num)/den would round twice and can
        # push an exactly integral expectation above the integer (caught by the oracle on hotspot_ub).
        return blocks * num / den
    return blocks * (1.0 - ipow((den - num) / den, k))


def contiguous_run(blocks, gl, element, num, den):
    """One run of ceil(f*P/element) elements. Returns (run bytes, aligned blocks, worst-offset blocks)."""
    _nested(gl, element)
    if num == 0:
        return 0, 0, 0
    span = blocks * gl
    run = element * ceil_div(num * span, element * den)
    return run, ceil_div(run, gl), min(blocks, (gl - element + run - 1) // gl + 1)


def dependency_refs(md, descriptor_bits, blocks):
    """References that fit beside the fixed descriptor fields; None if the descriptor does not fit."""
    spare = 8 * md - descriptor_bits
    if spare < 0:
        return None
    return spare // max(1, (blocks - 1).bit_length())


def overhead(mode, layout):
    """Exact capacity overhead as (numerator, denominator)."""
    if mode == "equal_payload":
        return layout["capacity_bytes"] - layout["payload_bytes"], layout["payload_bytes"]
    return layout["capacity_bytes"] - layout["payload_bytes"], layout["capacity_bytes"]


def pattern_metrics(layout, engines_per_bank, pattern, num, den):
    """Per-pattern counts for one machine and activity num/den."""
    gl, md, n = layout["logical_block_bytes"], layout["metadata_bytes_per_block"], layout["blocks"]
    element = pattern["element_bytes"]
    out = {}
    if pattern["kind"] == "contiguous":
        run, aligned, active = contiguous_run(n, gl, element, num, den)
        changed = run
        out["aligned_active"] = aligned
    elif pattern["kind"] == "bernoulli":
        active = bernoulli_active(n, gl, element, num, den)
        changed = num * (n * gl) / den
    else:
        raise ValueError("unknown pattern kind %r" % pattern["kind"])
    engines = layout["banks"] * engines_per_bank
    touched = active * (gl + md)
    out["active"] = active
    out["changed_bytes"] = changed
    out["touched_bytes"] = touched
    out["touched_per_changed"] = touched / changed if changed else None
    out["critical_lb"] = (gl + md) * max(1.0, active / engines) if active else 0.0
    out["hotspot_ub"] = (gl + md) * ceil_div(min(ceil(active), layout["max_blocks_per_bank"]), engines_per_bank)
    return out
