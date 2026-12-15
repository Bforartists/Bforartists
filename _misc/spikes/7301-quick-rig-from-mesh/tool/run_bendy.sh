#!/bin/bash
# run_bendy.sh <rigged name> [chain]
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
export BLENDER_USER_RESOURCES="$H/run/user_b"; export TEMP="$H/tmp"; export TMP="$H/tmp"; export PYTHONDONTWRITEBYTECODE=1
mkdir -p $H/results/r6
"$BFORARTISTS" -b --factory-startup "$H/blend/rigged/$1_rig.blend" --python-exit-code 1 --python "$H/tests/t6_bendy.py" -- --out "$H/results/r6" --chain "${2:-all}" 2>&1 | grep -E "RESULT|Error|Trace|line [0-9]|Exception"
