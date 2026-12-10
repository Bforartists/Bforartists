#!/bin/bash
# Makes the part asset and runs T1 to T4 headless (private settings and temp folders). Logs go to logs/.
W="$(cd "$(dirname "$0")" && pwd)"
cd "$W"; mkdir -p logs results assets tmp userres
R=./run_bfa.sh
# the joint references (from the Rigify rig files, read only) are made once
[ -f blend/ref_light.json ] || $R ../../split/rigs/rigify__biped_light.blend code/dump_refs.py "$W/blend/ref_light.json"
[ -f blend/ref_heavy.json ] || $R ../../split/rigs/rigify__biped_heavy.blend code/dump_refs.py "$W/blend/ref_heavy.json"
$R - code/make_part_assets.py "$W/assets" > logs/make_part_assets.log 2>&1 || echo "make_part_assets FAILED"
for s in light heavy; do
  $R blend/mesh__biped_$s.blend tests/t1_raycast.py $s > logs/t1_$s.log 2>&1 || echo "T1 $s FAILED"
  $R blend/mesh__biped_$s.blend tests/t2_placement.py $s > logs/t2_$s.log 2>&1 || echo "T2 $s FAILED"
done
for s in sculpt sculpt_hi; do $R blend/Arm-Sculpt-CC0.blend tests/t2_sculpt.py $s > logs/t2_$s.log 2>&1 || echo "T2 $s FAILED"; done
$R blend/mesh__biped_light.blend tests/t2_sculpt.py light > logs/t2_time_light.log 2>&1 || echo "T2 time light FAILED"
$R blend/mesh__biped_heavy.blend tests/t5_body_rule.py heavy > logs/t5_heavy.log 2>&1 || echo "T5 heavy FAILED"
$R blend/Arm-Sculpt-CC0.blend tests/t5_body_rule.py sculpt > logs/t5_sculpt.log 2>&1 || echo "T5 sculpt FAILED"
$R blend/mesh__biped_light.blend tests/t3_operator_headless.py > logs/t3.log 2>&1 || echo "T3 FAILED"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W/tests/t4_launcher_dryrun.ps1" > logs/t4.log 2>&1 || echo "T4 FAILED"
[ -d review/scripts ] && ./run_review_rerun.sh > logs/review_rerun.log 2>&1   # the independent review's scripts, read-only, against this code
grep -h -E "^T[1-5]" logs/*.log
echo "run_all done"
