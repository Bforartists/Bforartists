#!/bin/bash
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
export BLENDER_USER_RESOURCES="$H/run/user_plain"; export TEMP="$H/tmp"; export TMP="$H/tmp"; export PYTHONDONTWRITEBYTECODE=1
for n in "$@"; do
  "$H/run_bfa.sh" tests/t4_plain_save.py --mesh $n 2>&1 | grep -E "SAVED|Error|Trace|line [0-9]"
  "$BLENDER" -b --factory-startup --python-exit-code 1 --python "$H/tests/t4_plain_check.py" -- --mesh $n --work "$H" 2>&1 | grep -E "PLAIN|Error|Trace|line [0-9]"
done
