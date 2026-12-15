#!/bin/bash
# run_group.sh TAG "names..." [extra args]  - one process per mesh, in sequence
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
TAG="$1"; NAMES="$2"; shift 2
for n in $NAMES; do
  "$H/run_bfa.sh" tests/t2_all.py --names $n --tag $TAG "$@" 2>&1 | grep -E "RESULT|Error|Trace|line [0-9]|Exception"
done
echo GROUPDONE
