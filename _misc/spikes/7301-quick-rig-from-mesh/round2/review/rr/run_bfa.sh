#!/bin/bash
# run_bfa.sh [-f file.blend] script.py [args]: Bforartists headless for the review re-runs, private user/temp folders in review/rr; script path relative to this folder
R="$RIG_WORK/wp_l_quickrig/7301_round2/review/rr"
export BLENDER_USER_RESOURCES="$R/run/user"; export TEMP="$R/tmp"; export TMP="$R/tmp"; export PYTHONDONTWRITEBYTECODE=1
BLEND=""
if [ "$1" == "-f" ]; then BLEND="$2"; shift 2; fi
S="$1"; shift
"$BFORARTISTS" -b -Y --factory-startup $BLEND --python-exit-code 1 --python "$R/$S" -- "$@"
