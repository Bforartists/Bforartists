#!/bin/bash
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
for n in $(python -c "
import json,sys
a=json.load(open('$RIG_WORK/wp_l_quickrig/meshes/out/manifest.json'));b=json.load(open('$RIG_WORK/wp_l_quickrig/methods/review/heldout/out/manifest.json'))
print(' '.join(list(a)+list(b)))"); do
  "$H/run_bfa.sh" tests/t4_timing.py --names $n 2>&1 | grep -E "RESULT|Error|Trace|line [0-9]"
done
echo TIMEDONE
