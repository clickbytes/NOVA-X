#!/usr/bin/env python3
"""Illustrative architecture bounds; no measured performance or chip claims."""
from dataclasses import dataclass
import argparse
import json
import math
import unittest

def amdahl(f, s, h=0.0):
    if not (0 <= f <= 1 and s > 0 and h >= 0):
        raise ValueError("invalid fraction, speedup or overhead")
    return 1 / (1 - f + f / s + h)

def fixed_slots(n, labels, ref_bytes=4):
    return n * labels * ref_bytes

def csr(n, edges, ref_bytes=4, offset_bytes=4):
    return (n + 1) * offset_bytes + edges * ref_bytes

def transfer_ms(interactions, bytes_per_interaction, bandwidth_gbs):
    return interactions * bytes_per_interaction / (bandwidth_gbs * 1e9) * 1000

@dataclass(frozen=True)
class Kernel:
    interactions: int
    ops_per_interaction: float
    bytes_per_interaction: float
    sustained_gops: float
    sustained_gbs: float
    serial_latency_ms: float = 0
    network_ms: float = 0
    setup_ms: float = 0

    def bound_ms(self):
        if min(self.sustained_gops, self.sustained_gbs) <= 0:
            raise ValueError("positive rates required")
        compute = self.interactions * self.ops_per_interaction / (self.sustained_gops * 1e9) * 1000
        transfer = transfer_ms(self.interactions, self.bytes_per_interaction, self.sustained_gbs)
        return {"compute_ms": compute, "transfer_ms": transfer,
                "optimistic_ms": max(compute, transfer, self.serial_latency_ms, self.network_ms) + self.setup_ms}

def report():
    n = 1_000_000
    return {
        "status": "analytical scenarios only; no empirical calibration",
        "memory_bytes": {
            "asm002_register_relation_payload": (16 + 32*4)*4,
            "asm002_hypothetical_packed_payload": (16 + 32*4)*6//8,
            "fixed_four_labels": fixed_slots(n, 4),
            "csr_four_edges_per_entity": csr(n, 4*n),
            "csr_32_edges_per_entity": csr(n, 32*n),
            "all_pairs_directed": n*(n-1)*4,
            "11_fp64_values_per_entity": n*11*8,
        },
        "amdahl": [{"fraction": f, "kernel_speedup": s, "overhead": h,
                    "total_speedup": amdahl(f,s,h)}
                   for f in (0.2,0.5,0.8,0.95)
                   for s in (2,5,10,20)
                   for h in (0,0.05,0.30)],
        "transfer": [{"interactions": 32*n, "bytes_per_interaction": b,
                      "bandwidth_gbs": w, "minimum_transfer_ms": transfer_ms(32*n,b,w)}
                     for b in (16,32,64) for w in (25,100,400)],
        "hypothetical_kernel": Kernel(32*n, 50, 32, 500, 100, setup_ms=1).bound_ms(),
    }

class BoundsTests(unittest.TestCase):
    def test_amdahl(self):
        self.assertAlmostEqual(amdahl(.8,10,.05), 1/.33)
        self.assertAlmostEqual(amdahl(.2,10,.30), 1/1.12)
        self.assertEqual(amdahl(0,100),1)
    def test_memory(self):
        self.assertEqual(fixed_slots(1_000_000,4),16_000_000)
        self.assertEqual(csr(1_000_000,32_000_000),132_000_004)
    def test_transfer(self):
        self.assertAlmostEqual(transfer_ms(32_000_000,32,100),10.24)
    def test_bound(self):
        self.assertAlmostEqual(Kernel(32_000_000,50,32,500,100,setup_ms=1).bound_ms()["optimistic_ms"],11.24)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=[__file__])
    else:
        print(json.dumps(report(), indent=2))
