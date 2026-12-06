#!/bin/bash
# X10 test power: each X10_MUTANT breaks one URF0 path; the suite must fail (wrong case or assertion crash).
cd "$(dirname "$0")" || exit 2
rc=0; tmp=$(mktemp -d)
for m in bfs_noself tri_add spring_sign sparse_diag_dropped fdtd_offset; do
  X10_MUTANT=$m python3 x10_suite.py > "$tmp/m.json" 2> "$tmp/m.err"; code=$?
  if [ $code -ne 0 ]; then echo "$m: detected (exit $code; $(python3 -c "
import json,sys
try:
  r=json.load(open('$tmp/m.json')); print(sum(1 for v in r['cases'].values() for c in v if not c['passed']),'failing cases')
except Exception: print('assertion/crash:', open('$tmp/m.err').read().strip().splitlines()[-1][:60])"))"
  else echo "$m: NOT DETECTED"; rc=1; fi
done
exit $rc
