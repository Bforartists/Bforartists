#!/bin/bash
# run_puppet.sh <rigged blend name without _rig.blend> ... -> results/r5/<name>_rig.puppet.json
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
export BLENDER_USER_RESOURCES="$H/run/user_p"; export TEMP="$H/tmp"; export TMP="$H/tmp"; export PYTHONDONTWRITEBYTECODE=1
mkdir -p $H/results/r5
for n in "$@"; do
  "$BFORARTISTS" -b --factory-startup "$H/blend/rigged/${n}_rig.blend" --python-exit-code 1 --python "$H/tests/t5_puppet.py" -- --out "$H/results/r5" 2>&1 | grep -E "RESULT|SETUP|Error|Trace|line [0-9]|Exception"
done
