"""Command line: run from research/pca as `python -m architect <command>`.

  validate FILE...   validate manifests; exit 1 if any is rejected
  sweep [--check]    run P01 and write results/ (or compare with committed results)
  test               run the independent oracle and acceptance tests
  p04 [--check]      run the P04 selector study (results/P04_summary.json; negative predictions do not fail the check)
  p03 [--check]      run the P03 charged-cost model (results/P03_summary.json)
  p02 [--check]      run the P02 microcode acceptance (writes results/P02_summary.json, or compares with it)
"""
import gzip
import json
import os
import sys
import unittest

from .optimizer import sweep
from .schema.validator import validate_file


def _write(path, data, mode="w"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if mode == "w":
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
    else:
        with open(path, "wb") as f:
            f.write(data)


def cmd_validate(paths):
    bad = 0
    for path in paths:
        report = validate_file(path)
        bad += not report["ok"]
        print(json.dumps({"file": path, **report}, indent=1))
    return 1 if bad else 0


def cmd_sweep(check):
    summary, rows, text = sweep.run()
    summary_path = os.path.join(sweep.RESULTS, "P01_summary.json")
    rows_path = os.path.join(sweep.RESULTS, "P01_rows.csv.gz")
    if check:
        with open(summary_path, encoding="utf-8") as f:
            committed = json.load(f)
        with gzip.open(rows_path, "rb") as f:
            committed_rows = f.read().decode("utf-8")
        problems = []
        if committed_rows != text:
            problems.append("rows differ from committed P01_rows.csv.gz")
        if sweep.deterministic_view(committed) != sweep.deterministic_view(summary):
            problems.append("summary differs from committed P01_summary.json")
        print(json.dumps({"rows_sha256": summary["rows_sha256"], "committed_rows_sha256": committed["rows_sha256"],
                          "problems": problems, "run": summary["run"]}, indent=1))
        return 1 if problems else 0
    _write(summary_path, json.dumps(summary, indent=1) + "\n")
    _write(rows_path, gzip.compress(text.encode("utf-8"), compresslevel=9, mtime=0), "wb")
    from .visualization import charts
    written = charts.write_all(summary, rows, os.path.join(sweep.RESULTS, "charts"))
    print(json.dumps({"rows": summary["rows"], "rows_sha256": summary["rows_sha256"], "counts": summary["counts"],
                      "internal_violations": summary["internal_violations"],
                      "hand_values_ok": all(h["ok"] for h in summary["hand_values"]), "charts": written,
                      "elapsed_ns": summary["run"]["elapsed_ns"]}, indent=1))
    return 0


def cmd_test():
    here = os.path.dirname(os.path.abspath(__file__))
    suite = unittest.defaultTestLoader.discover(os.path.join(here, "tests"), top_level_dir=os.path.dirname(here))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


def cmd_p02(check):
    from . import p02_campaign
    summary = p02_campaign.run_all()
    path = os.path.join(sweep.RESULTS, "P02_summary.json")
    text = json.dumps(summary, indent=1) + chr(10)
    if check:
        with open(path, encoding="utf-8") as f:
            committed = f.read()
        same = committed == text
        print(json.dumps({"matches_committed": same, "predictions": summary["predictions"]}, indent=1))
        return 0 if same and all(summary["predictions"].values()) else 1
    _write(path, text)
    print(text)
    return 0 if all(summary["predictions"].values()) else 1


def cmd_p03(check):
    from . import p03_campaign
    summary = p03_campaign.run_all()
    path = os.path.join(sweep.RESULTS, "P03_summary.json")
    text = json.dumps(summary, indent=1) + chr(10)
    if check:
        with open(path, encoding="utf-8") as f:
            same = f.read() == text
        print(json.dumps({"matches_committed": same, "predictions": summary["predictions"]}, indent=1))
        return 0 if same and all(summary["predictions"].values()) else 1
    _write(path, text)
    print(json.dumps(summary["predictions"], indent=1))
    return 0 if all(summary["predictions"].values()) else 1


def cmd_p04(check):
    from . import p04_campaign
    summary = p04_campaign.run_all()
    path = os.path.join(sweep.RESULTS, "P04_summary.json")
    text = json.dumps(summary, indent=1) + chr(10)
    if check:
        with open(path, encoding="utf-8") as f:
            same = f.read() == text
        print(json.dumps({"matches_committed": same, "predictions": summary["predictions"]}, indent=1))
        return 0 if same else 1
    _write(path, text)
    print(json.dumps(summary["predictions"], indent=1))
    return 0


def main(argv):
    if not argv or argv[0] not in ("validate", "sweep", "test", "p02", "p03", "p04"):
        print(__doc__)
        return 2
    if argv[0] == "validate":
        return cmd_validate(argv[1:])
    if argv[0] == "sweep":
        return cmd_sweep("--check" in argv[1:])
    if argv[0] == "p04":
        return cmd_p04("--check" in argv[1:])
    if argv[0] == "p03":
        return cmd_p03("--check" in argv[1:])
    if argv[0] == "p02":
        return cmd_p02("--check" in argv[1:])
    return cmd_test()


sys.exit(main(sys.argv[1:]))
