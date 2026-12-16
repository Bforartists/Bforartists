#!/bin/bash
# Runs every headless test of the work folder in order; logs in logs\, numbers in results\*.json, the summary table at the end.
# usage: ./run_all.sh     (a few minutes; needs no window and no GPU; exits 1 when a test fails or a summary line fails)
cd "$(dirname "$0")"
T="$RIG_WORK/wp_l_quickrig/7292_bendy/tests"
FAIL=0
run() {   # run <name> <script> [args]
  local n="$1"; shift
  ./run_bfa.sh - "$T/$1.py" "${@:2}" > logs/$n.log 2>&1; local c=$?
  echo "$n exit $c"; [ $c -ne 0 ] && FAIL=1
}
run make_fixtures make_fixtures
run make_mesh_fixtures make_mesh_fixtures
for t in t2_bend t3_stretch t4_options t5_undo t6_remove t_chains t_edit_grow t_pose_convert t_remove_rule t_keys t_follow t_meshes t8_register t7_save q2_segments q2_cost; do
  run $t $t
done
for n in s12 arms branch; do
  ./run_plain.sh $RIG_WORK/wp_l_quickrig/7292_bendy/blend/t7_$n.blend $T/t7_plain.py $n > logs/t7_plain_$n.log 2>&1; c=$?
  echo "t7_plain $n exit $c"; [ $c -ne 0 ] && FAIL=1
done
python $T/summarize.py | tee logs/summary.md; [ ${PIPESTATUS[0]} -ne 0 ] && FAIL=1
[ $FAIL -eq 0 ] && echo "RUN_ALL PASSED" || echo "RUN_ALL FAILED"
exit $FAIL
