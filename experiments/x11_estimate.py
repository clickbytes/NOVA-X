"""X11 estimator: area, mapped combinational delay and first-order energy accounting from Yosys/ABC outputs and the sky130hd liberty file.

Usage: python x11_estimate.py LIB.lib OUTDIR X09_bench.json X10_harvard.json > x11.json
Protocol: experiments/X11_PROTOCOL.md (frozen before the first run).
"""
import json, re, sys, hashlib

lib_path, outdir, bench_path, harv_path = sys.argv[1:5]
V = 1.8; ALPHAS = (0.05, 0.1, 0.2)


def parse_lib(path):
    area, pins, unit, seq = {}, {}, None, set()
    cell = pin = None
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r'\s*capacitive_load_unit\s*\(\s*([\d.]+)\s*,\s*"?(\w+)"?\s*\)', line)
        if m: unit = (float(m.group(1)), m.group(2))
        m = re.match(r'\s*cell\s*\(\s*"?([\w]+)"?\s*\)', line)
        if m: cell = m.group(1); area[cell] = None; pins[cell] = {}; pin = None; continue
        if cell is None: continue
        if re.match(r'\s*(ff|latch)\s*\(', line): seq.add(cell)
        m = re.match(r'\s*area\s*:\s*([\d.eE+-]+)\s*;', line)
        if m and area[cell] is None: area[cell] = float(m.group(1)); continue
        m = re.match(r'\s*pin\s*\(\s*"?([\w]+)"?\s*\)', line)
        if m: pin = m.group(1); pins[cell][pin] = dict(cap=0.0, dir=None); continue
        if pin is None: continue
        m = re.match(r'\s*direction\s*:\s*"?(\w+)"?\s*;', line)
        if m: pins[cell][pin]["dir"] = m.group(1); continue
        m = re.match(r'\s*capacitance\s*:\s*([\d.eE+-]+)\s*;', line)
        if m: pins[cell][pin]["cap"] = float(m.group(1))
    assert unit == (1.0, "pf"), unit  # capacitances are in pF
    cin = {c: sum(p["cap"] for p in ps.values() if p["dir"] == "input") for c, ps in pins.items()}
    return area, cin, seq


def parse_stat(path):
    counts = {}
    for line in open(path):
        m = re.match(r'\s+(\d+)\s+[\d.eE+-]+\s+(sky130_fd_sc_hd__\w+)\s*$', line)
        if m: counts[m.group(2)] = int(m.group(1))
    return counts


def delay_ps(path):
    d = None
    for line in open(path):
        m = re.search(r'WireLoad = "none".*Delay =\s*([\d.]+) ps', line)
        if m: d = float(m.group(1))
    return d


area, cin, seq = parse_lib(lib_path)
bench = json.load(open(bench_path)); harv = json.load(open(harv_path))
designs = ["rel_core", "gre", "pico_fast", "pico_small"]; res = {}
for dsg in designs:
    res[dsg] = {}
    for T in (4000, 10000):
        c = parse_stat("%s/%s_T%d.stat" % (outdir, dsg, T)); dl = delay_ps("%s/%s_T%d.log" % (outdir, dsg, T))
        missing = [k for k in c if area.get(k) is None]; assert not missing, missing
        total = sum(n * area[k] for k, n in c.items()); ff = sum(n for k, n in c.items() if k in seq)
        c_in_ff = sum(n * cin[k] for k, n in c.items()) * 1000.0  # pF -> fF
        res[dsg]["T%d" % T] = dict(cells=sum(c.values()), flip_flops=ff, area_um2=round(total, 1), comb_delay_ps=dl,
                                  freq_upper_bound_mhz=round(1e6 / dl, 1), input_cap_ff=round(c_in_ff, 1),
                                  energy_per_cycle_pj={str(a): round(a * c_in_ff * 1e-15 * V * V * 1e12, 3) for a in ALPHAS})
base = {k: res[k]["T10000"] for k in designs}
tot = {"shared_bus": bench["total_cycles"], "zero_wait_instruction_port": harv["total_cycles"]}
ratios = {}
for mode, cy in tot.items():
    for p in ("pico_fast", "pico_small"):
        ratios["%s: %s over gre" % (mode, p)] = round((cy[p] * base[p]["input_cap_ff"]) / (cy["gre"] * base["gre"]["input_cap_ff"]), 2)
preds = dict(
    P1_area_gre_lt_small_lt_fast=base["gre"]["area_um2"] < base["pico_small"]["area_um2"] < base["pico_fast"]["area_um2"],
    P2_core_delay_lt_engine=base["rel_core"]["comb_delay_ps"] < base["gre"]["comb_delay_ps"],
    P3_energy_ratio_fast_over_engine_gt_1=all(v > 1 for k, v in ratios.items() if "pico_fast" in k))
same_targets = all(res[d]["T4000"] == res[d]["T10000"] for d in designs)
print(json.dumps(dict(protocol="X11", liberty_sha256=hashlib.sha256(open(lib_path, "rb").read()).hexdigest(), supply_v=V,
                      targets_ps=[4000, 10000], targets_gave_identical_results=same_targets, designs=res,
                      energy_ratio_equal_alpha_input_cap_only=ratios, predictions=preds,
                      note="Pre-layout estimate: no wires, clock tree, placement or signoff STA; delay excludes clk-to-Q and setup; energy is accounting at assumed switching factor, not a measurement."), indent=1))
