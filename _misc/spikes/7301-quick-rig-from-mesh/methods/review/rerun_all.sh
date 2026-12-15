#!/bin/bash
# rerun_all.sh MESHDIR OUTROOT REPS [names...]  - every method on every mesh, one process per (method, mesh), in sequence
R="$RIG_WORK/wp_l_quickrig/methods/review"
MD="$1"; OUT="$2"; REPS="$3"; shift 3
NAMES="$@"
if [ -z "$NAMES" ]; then NAMES=$(python -c "import json,sys;print(' '.join(json.load(open(sys.argv[1]))))" "$MD/manifest.json"); fi
for m in m1 m2 m3; do
  for n in $NAMES; do
    "$R/run_bfa.sh" rerun.py --method $m --meshdir "$MD" --names $n --reps $REPS --out "$OUT/$m" 2>&1 | grep -E "RESULT|Error|Traceback|line [0-9]" 
  done
done
echo ALLDONE
