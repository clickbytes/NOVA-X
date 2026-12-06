"""P00: validator for pca-architect-0.1 machine manifests (standard library only).

A manifest declares physical (P), boot-time configurable (C) and runtime dynamic (D)
parameters. The validator rejects unknown keys, wrong types, out-of-range values,
physically inconsistent or overcommitted configurations and runtime requests that
would need hardware the manifest does not have. It reports derived memory layout
counts; it does not estimate time, energy or area.
"""
import copy
import json
import math
import os

SCHEMA_ID = "pca-architect-0.1"
REGISTRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "parameters.json")

with open(REGISTRY_PATH, encoding="utf-8") as _f:
    REGISTRY = json.load(_f)
PARAMS = {p["path"]: p for p in REGISTRY["parameters"]}
SECTIONS = set(REGISTRY["sections"])
TOP_LEVEL = REGISTRY["top_level"]
GRANULARITY_PATH = "configurable.memory.logical_block_bytes"
ADAPTIVE_KEYS = ("adaptive_min_block_bytes", "adaptive_max_block_bytes", "metadata_reserved_bytes")


def ceil_div(a, b):
    return -(-a // b)


def _issue(code, path, message):
    return {"code": code, "path": path, "message": message}


def get(manifest, path, default=None):
    cur = manifest
    for key in path.split("."):
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def _set(manifest, path, value):
    *parents, leaf = path.split(".")
    cur = manifest
    for key in parents:
        cur = cur.setdefault(key, {})
    cur[leaf] = value


def _is_int(v):
    return type(v) is int


def check_value(spec, value):
    """Return (code, message) for the first violated per-parameter rule, else None."""
    t = spec["type"]
    if t == "int":
        if not _is_int(value):
            return "E-TYPE", "expected integer"
        return _check_int(spec, value)
    if t == "number":
        if type(value) not in (int, float) or value != value or value in (math.inf, -math.inf):
            return "E-TYPE", "expected finite number"
        if "exclusive_min" in spec and not value > spec["exclusive_min"]:
            return "E-RANGE", "must exceed %s" % spec["exclusive_min"]
        return None
    if t == "bool":
        return None if type(value) is bool else ("E-TYPE", "expected boolean")
    if t == "string":
        if not isinstance(value, str):
            return "E-TYPE", "expected string"
        if "enum" in spec and value not in spec["enum"]:
            return "E-ENUM", "expected one of %s" % spec["enum"]
        return None
    if t in ("int-list", "string-list"):
        item_ok = _is_int if t == "int-list" else (lambda v: isinstance(v, str))
        if not isinstance(value, list) or not value or not all(item_ok(v) for v in value):
            return "E-TYPE", "expected nonempty list of %s" % ("integers" if t == "int-list" else "strings")
        if spec.get("unique") and len(set(value)) != len(value):
            return "E-RANGE", "items must be unique"
        if "length" in spec and len(value) != spec["length"]:
            return "E-RANGE", "expected %d items" % spec["length"]
        for v in value:
            if "enum" in spec and v not in spec["enum"]:
                return "E-ENUM", "expected items from %s" % spec["enum"]
            if t == "int-list":
                bad = _check_int(spec, v)
                if bad:
                    return bad
        return None
    raise ValueError("unknown registry type %r" % t)


def _check_int(spec, value):
    if "enum" in spec and value not in spec["enum"]:
        return "E-ENUM", "expected one of %s" % spec["enum"]
    if ("min" in spec and value < spec["min"]) or ("max" in spec and value > spec["max"]):
        return "E-RANGE", "expected %s..%s" % (spec.get("min"), spec.get("max"))
    if spec.get("pow2") and value & (value - 1):
        return "E-POW2", "expected a power of two"
    return None


def _walk(node, prefix, errors):
    for key, value in node.items():
        path = prefix + "." + key if prefix else key
        if not prefix and key in TOP_LEVEL:
            continue
        if path in SECTIONS:
            if isinstance(value, dict):
                _walk(value, path, errors)
            else:
                errors.append(_issue("E-TYPE", path, "section must be an object"))
        elif path not in PARAMS:
            errors.append(_issue("E-UNKNOWN-KEY", path, "not in parameter registry"))


def _check_fields(m, errors):
    for key, spec in TOP_LEVEL.items():
        if key not in m:
            if spec["required"]:
                errors.append(_issue("E-MISSING", key, "required"))
            continue
        v = m[key]
        ok = {"string": lambda: isinstance(v, str),
              "string-list": lambda: isinstance(v, list) and all(isinstance(s, str) for s in v),
              "request-list": lambda: isinstance(v, list)}[spec["type"]]()
        if not ok:
            errors.append(_issue("E-TYPE", key, "expected %s" % spec["type"]))
    for section in REGISTRY["required_sections"]:
        if not isinstance(get(m, section), dict):
            errors.append(_issue("E-MISSING", section, "required section"))
    for path, spec in PARAMS.items():
        parent = path.rsplit(".", 1)[0]
        if not isinstance(get(m, parent), dict):
            continue
        value = get(m, path)
        if value is None:
            if spec["required"]:
                errors.append(_issue("E-MISSING", path, "required when %s is present" % parent))
            continue
        bad = check_value(spec, value)
        if bad:
            errors.append(_issue(bad[0], path, bad[1]))


def memory_layout(m):
    """Derive the bank-local memory layout. Returns (layout, issue-or-None)."""
    cap = get(m, "physical.memory.capacity_bytes")
    banks = get(m, "physical.memory.banks")
    gl = get(m, GRANULARITY_PATH)
    md = get(m, "configurable.memory.metadata_bytes_per_block")
    payload = get(m, "configurable.memory.payload_bytes")
    adaptive = get(m, "configurable.memory.adaptive_granularity", False)
    if get(m, "configurable.memory.descriptor_bits") > 8 * md:
        return None, _issue("E-DESCRIPTOR", "configurable.memory.metadata_bytes_per_block",
                            "descriptor needs %d bits, metadata holds %d" % (get(m, "configurable.memory.descriptor_bits"), 8 * md))
    if cap % banks:
        return None, _issue("E-DIVIDES", "physical.memory.banks", "capacity is not divisible into equal banks")
    cb = cap // banks
    if not adaptive:
        for key in ADAPTIVE_KEYS:
            if get(m, "configurable.memory." + key) is not None:
                return None, _issue("E-DEPENDENCY", "configurable.memory." + key, "set without adaptive_granularity")
        if gl + md > cb:
            return None, _issue("E-BLOCK-EXCEEDS-BANK", GRANULARITY_PATH,
                                "block plus metadata (%d B) exceeds bank capacity %d B; blocks do not span banks" % (gl + md, cb))
        if payload is None:
            per_bank = cb // (gl + md)
            n = banks * per_bank
            payload = n * gl
            max_per_bank = per_bank
        else:
            n = ceil_div(payload, gl)
            max_per_bank = ceil_div(n, banks)
            if max_per_bank * (gl + md) > cb:
                return None, _issue("E-OVERCOMMIT", "configurable.memory.payload_bytes",
                                    "payload and metadata need %d B in the fullest bank, bank holds %d B" % (max_per_bank * (gl + md), cb))
        metadata = n * md
        reserved = None
    else:
        lo, hi, reserved = (get(m, "configurable.memory." + k) for k in ADAPTIVE_KEYS)
        for key, value in zip(ADAPTIVE_KEYS + ("payload_bytes",), (lo, hi, reserved, payload)):
            if value is None:
                return None, _issue("E-DEPENDENCY", "configurable.memory." + key, "required by adaptive_granularity")
        if not lo <= gl <= hi:
            return None, _issue("E-RANGE", GRANULARITY_PATH, "outside adaptive range %d..%d" % (lo, hi))
        if reserved % banks:
            return None, _issue("E-DIVIDES", "configurable.memory.metadata_reserved_bytes", "not divisible by banks")
        finest = ceil_div(payload, lo) * md
        if reserved < finest:
            return None, _issue("E-RESERVATION", "configurable.memory.metadata_reserved_bytes",
                                "finest admitted granularity needs %d descriptor bytes" % finest)
        size = lo
        while size <= hi:
            need = ceil_div(ceil_div(payload, size), banks) * size + reserved // banks
            if need > cb:
                return None, _issue("E-OVERCOMMIT", "configurable.memory.payload_bytes",
                                    "at %d B blocks the fullest bank needs %d B, holds %d B" % (size, need, cb))
            size *= 2
        n = ceil_div(payload, gl)
        max_per_bank = ceil_div(n, banks)
        metadata = reserved
    padding = n * gl - payload
    layout = {"capacity_bytes": cap, "banks": banks, "bank_capacity_bytes": cb, "logical_block_bytes": gl,
              "metadata_bytes_per_block": md, "blocks": n, "max_blocks_per_bank": max_per_bank,
              "payload_bytes": payload, "padding_bytes": padding, "metadata_total_bytes": metadata,
              "live_descriptor_bytes": n * md, "stranded_bytes": cap - payload - padding - metadata,
              "adaptive": bool(adaptive)}
    if layout["stranded_bytes"] < 0 or n < 1:
        return None, _issue("E-OVERCOMMIT", "physical.memory.capacity_bytes", "no feasible allocation")
    return layout, None


def _capability_errors(m):
    errors = []
    installed = get(m, "physical.runtime_modes", ["full"])
    modes = get(m, "dynamic.modes")
    if modes is not None and not set(modes) <= set(installed):
        errors.append(_issue("E-CAPABILITY", "dynamic.modes", "not installed: %s" % sorted(set(modes) - set(installed))))
    pairs = (("dynamic.active_engines_per_bank", "physical.memory.engines_per_bank"),
             ("dynamic.enabled_vector_lanes", "physical.compute.vector_lanes"))
    for dyn, phys in pairs:
        value = get(m, dyn)
        if value is not None and value > get(m, phys, 0):
            errors.append(_issue("E-CAPABILITY", dyn, "requests %d, %s installs %d" % (value, phys, get(m, phys, 0))))
    precision = get(m, "dynamic.precision_bits")
    if precision is not None and not set(precision) <= set(get(m, "physical.compute.precision_bits", [])):
        errors.append(_issue("E-CAPABILITY", "dynamic.precision_bits", "precision not installed"))
    return errors


def _cross_checks(m, errors, warnings):
    layout, bad = memory_layout(m)
    if bad:
        errors.append(bad)
    elif get(m, "physical.memory.engines_per_bank") > layout["max_blocks_per_bank"]:
        warnings.append(_issue("W-IDLE-ENGINES", "physical.memory.engines_per_bank",
                               "%d engines per bank but at most %d blocks per bank" % (get(m, "physical.memory.engines_per_bank"), layout["max_blocks_per_bank"])))
    if isinstance(get(m, "physical.microcode"), dict):
        ib = get(m, "physical.microcode.instruction_bits")
        if get(m, "physical.microcode.program_store_bytes") % (ib // 8):
            errors.append(_issue("E-ALIGN", "physical.microcode.program_store_bytes", "not a multiple of the instruction size"))
        if get(m, "physical.memory.engines_per_bank") == 0:
            warnings.append(_issue("W-MICROCODE-NO-ENGINES", "physical.microcode", "microcode store without engines"))
    if isinstance(get(m, "physical.fabric"), dict):
        topology = get(m, "physical.fabric.topology")
        dims = get(m, "physical.fabric.dimensions")
        endpoints = get(m, "physical.fabric.endpoints")
        if topology == "mesh" and dims is None:
            errors.append(_issue("E-TOPOLOGY", "physical.fabric.dimensions", "mesh requires dimensions"))
        elif topology == "mesh" and dims[0] * dims[1] != endpoints:
            errors.append(_issue("E-TOPOLOGY", "physical.fabric.dimensions", "mesh product %d != endpoints %d" % (dims[0] * dims[1], endpoints)))
        elif topology != "mesh" and dims is not None:
            errors.append(_issue("E-TOPOLOGY", "physical.fabric.dimensions", "dimensions apply only to mesh"))
        attached = get(m, "physical.memory.banks") + get(m, "physical.compute.scalar_cores", 0)
        if endpoints < attached:
            errors.append(_issue("E-TOPOLOGY", "physical.fabric.endpoints", "%d endpoints for %d banks and cores" % (endpoints, attached)))
    errors.extend(_capability_errors(m))
    if get(m, "physical.power_budget_w") is not None:
        warnings.append(_issue("W-UNMODELED", "physical.power_budget_w", "accepted but not modeled in 0.1"))
    return layout


def evaluate_request(state, layout, request):
    """Evaluate one runtime request against an accepted state. Returns a result dict."""
    if (not isinstance(request, dict) or set(request) != {"op", "path", "value", "at"} or request["op"] != "set"
            or request["at"] not in ("immediate", "epoch_boundary") or request["path"] not in PARAMS):
        return {"ok": False, "code": "E-REQUEST", "message": "expected {op: set, path: registry path, value, at: immediate|epoch_boundary}"}
    path, value = request["path"], request["value"]
    spec = PARAMS[path]
    if spec["class"] == "P":
        return {"ok": False, "code": "E-IMMUTABLE", "message": "physical parameter; a runtime request cannot add or remove hardware"}
    if spec["class"] == "C":
        if path != GRANULARITY_PATH or not get(state, "configurable.memory.adaptive_granularity", False):
            return {"ok": False, "code": "E-BOOT-ONLY", "message": "boot-time parameter"}
        bad = check_value(spec, value)
        if bad:
            return {"ok": False, "code": bad[0], "message": bad[1]}
        if request["at"] != "epoch_boundary":
            return {"ok": False, "code": "E-EPOCH", "message": "granularity changes only at an epoch boundary"}
        lo, hi = get(state, "configurable.memory.adaptive_min_block_bytes"), get(state, "configurable.memory.adaptive_max_block_bytes")
        if not lo <= value <= hi:
            return {"ok": False, "code": "E-RANGE", "message": "outside provisioned range %d..%d" % (lo, hi)}
        md, payload = get(state, "configurable.memory.metadata_bytes_per_block"), get(state, "configurable.memory.payload_bytes")
        old, new = layout["blocks"], ceil_div(payload, value)
        if value == get(state, GRANULARITY_PATH):
            return {"ok": True, "noop": True, "cost": {"descriptor_bytes_written": 0, "peak_descriptor_bytes": old * md, "payload_bytes_moved": 0}}
        peak = (old + new) * md
        reserved = get(state, "configurable.memory.metadata_reserved_bytes")
        if peak > reserved:
            return {"ok": False, "code": "E-RESERVATION", "message": "old plus new descriptors need %d B, reservation %d B" % (peak, reserved)}
        return {"ok": True, "cost": {"descriptor_bytes_written": new * md, "peak_descriptor_bytes": peak, "payload_bytes_moved": "unmodeled"}}
    bad = check_value(spec, value)
    if bad:
        return {"ok": False, "code": bad[0], "message": bad[1]}
    trial = copy.deepcopy(state)
    _set(trial, path, value)
    errors = _capability_errors(trial)
    if errors:
        return {"ok": False, "code": errors[0]["code"], "message": errors[0]["message"]}
    return {"ok": True, "cost": {"payload_bytes_moved": 0}}


def validate(manifest):
    """Validate a manifest. Returns {ok, errors, warnings, layout, requests}."""
    errors, warnings = [], []
    report = {"ok": False, "errors": errors, "warnings": warnings, "layout": None, "requests": []}
    if not isinstance(manifest, dict):
        errors.append(_issue("E-TYPE", "", "manifest must be an object"))
        return report
    if manifest.get("schema") != SCHEMA_ID:
        errors.append(_issue("E-SCHEMA", "schema", "only %s is supported, got %r" % (SCHEMA_ID, manifest.get("schema"))))
        return report
    _walk(manifest, "", errors)
    _check_fields(manifest, errors)
    if errors:
        return report
    layout = _cross_checks(manifest, errors, warnings)
    if errors:
        return report
    report["ok"], report["layout"] = True, layout
    state = copy.deepcopy(manifest)
    state.pop("requests", None)
    for index, request in enumerate(manifest.get("requests", [])):
        result = evaluate_request(state, layout, request)
        result["index"] = index
        report["requests"].append(result)
        if result["ok"] and not result.get("noop"):
            _set(state, request["path"], request["value"])
            if request["path"] == GRANULARITY_PATH:
                layout, _ = memory_layout(state)
    return report


def validate_file(path):
    with open(path, encoding="utf-8") as f:
        return validate(json.load(f))
