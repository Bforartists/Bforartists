#!/bin/bash
# Builds the rig and runs every test, in order. Logs in logs/, results in results/. Bforartists and plain Blender are started
# only headless (-b -Y --factory-startup --python-exit-code 1) with private settings and temp folders (see run_bfa.sh).
cd "$(dirname "$0")"
W=$RIG_WORK/7179_arm_noscript
SRC=$RIG_TESTFILES/rigs/rigify__biped_light.blend
mkdir -p logs results blend tmp
rm -f logs/run_all.log
FAIL=0
step() {   # step <name> <command...>
  local name=$1; shift
  "$@" > "logs/$name.log" 2>&1
  local rc=$?
  local bad=$(grep -c "Traceback\|Error: script failed" "logs/$name.log")
  echo "$name exit=$rc tracebacks=$bad :: $(grep -h '^T[0-9]b\? \|^F[0-9] \|^HOPS\|^BUILD_REPORT' "logs/$name.log" | head -1 | cut -c1-150)" | tee -a logs/run_all.log
  [ $rc -ne 0 ] && FAIL=1
}
step build_arm bash build_arm.sh
for p in bfa blender; do
  step t1_$p ./run_bfa.sh $p $W/blend/arm_noscript.blend $W/tests/t1_content.py $W/results/t1_$p.json
  step t2_$p ./run_bfa.sh $p $W/blend/arm_noscript.blend $W/tests/t2_states.py $W/results/t2_$p.json
  step t4_$p ./run_bfa.sh $p - $W/tests/t4_expressions.py $W/results/expressions_$p.json
  step t4b_$p ./run_bfa.sh $p $W/blend/arm_noscript.blend $W/tests/t4b_rig_drivers.py $W/results/expressions_$p.json $W/results/t4b_rig_drivers_$p.json
done
step t2_compare python tests/t2_compare.py results/t2_bfa.json results/t2_blender.json results/t2_compare.json
step t4_table python tests/t4_table.py results EXPRESSIONS.md
step t3_operators ./run_bfa.sh bfa $W/blend/arm_noscript.blend $W/tests/t3_operators.py $W/code $W/results/t3_operators.json
step t3b_panel ./run_bfa.sh bfa $W/blend/arm_noscript.blend $W/tests/t3b_panel.py $W/code $W/results/t3b_panel.json
for f in arm_noscript arm_noscript_nospaces; do
  step t5_$f ./run_bfa.sh bfa $W/blend/$f.blend $W/tests/t5_hops.py $W/results/t5_hops_$f.json
done
step f9_stale_before ./run_bfa.sh bfa $W/blend/sanity_unchanged.blend $W/tests/f9_stale_weights.py $W/results/f9_sanity_unchanged.json
step f9_stale_after ./run_bfa.sh bfa $W/blend/arm_noscript.blend $W/tests/f9_stale_weights.py $W/results/f9_arm_noscript.json
for wb in 40 80; do
  step f5_base_hinge_$wb ./run_bfa.sh bfa $W/blend/arm_noscript.blend $W/tests/f5_twist_sweep.py $W/results/f5_baseline_w$wb.json $wb
  step f5_xzy_hinge_$wb ./run_bfa.sh bfa $W/blend/f5/twist_XZY.blend $W/tests/f5_twist_sweep.py $W/results/f5_XZY_w$wb.json $wb
  step f5_base_side_$wb ./run_bfa.sh bfa $W/blend/arm_noscript.blend $W/tests/f5_twist_sweep.py $W/results/f5_baseline_side_w$wb.json $wb side
  step f5_xzy_side_$wb ./run_bfa.sh bfa $W/blend/f5/twist_XZY.blend $W/tests/f5_twist_sweep.py $W/results/f5_XZY_side_w$wb.json $wb side
done
step launcher_dryrun powershell -NoProfile -ExecutionPolicy Bypass -File launch_user_window.ps1 -DryRun
step launcher_dryrun_plain powershell -NoProfile -ExecutionPolicy Bypass -File launch_user_window.ps1 -Plain -DryRun
echo "run_all finished, any step failed: $FAIL" | tee -a logs/run_all.log
