#!/bin/bash
# Makes the assets and the torso stand, runs T1 to T4 headless with private settings and temp folders (see run_bfa.sh / run_blender.sh).
# Logs in logs/, results in results/ (JSON). Nothing is started with a window.
cd "$(dirname "$0")"
W="$(pwd)"; mkdir -p logs results tmp userres userres_blender
R=./run_bfa.sh
[ -f blend/ref_light.json ] || $R ../../split/rigs/rigify__biped_light.blend code/dump_refs.py "$W/blend/ref_light.json"
for s in body_female_stylized body_male_stylized; do [ -f blend/ref_$s.json ] || $R ../../split/rigs/rigify__$s.blend code/dump_refs.py "$W/blend/ref_$s.json"; done
$R - code/make_part_assets.py "$W/assets" > logs/make_part_assets.log 2>&1 || echo "make_part_assets FAILED"
$R blend/arm_noscript.blend code/make_torso_socket.py "$W/blend/torso_socket.blend" > logs/make_torso_socket.log 2>&1 || echo "make_torso_socket FAILED"
./tests/run_t1.sh
for s in sculpt sculpt_hi; do $R blend/Arm-Sculpt-CC0.blend tests/t1_sculpt.py $s > logs/t1_$s.log 2>&1 || echo "T1 $s FAILED"; done
$R blend/torso_socket.blend tests/t2_build.py socket arm "$W/tmp/socket_arm.blend" > logs/t2_socket_arm.log 2>&1 || echo "T2 socket arm FAILED"
for v in chain2 chain3; do $R blend/torso_socket.blend tests/t2_build.py socket $v > logs/t2_socket_$v.log 2>&1 || echo "T2 socket $v FAILED"; done
T_AIM=0.5 $R blend/Arm-Sculpt-CC0.blend tests/t2_build.py sculpt3k arm "$W/tmp/sculpt3k_arm.blend" > logs/t2_sculpt3k_arm.log 2>&1 || echo "T2 sculpt3k FAILED"
T_AIM=0.5 $R blend/Arm-Sculpt-CC0.blend tests/t2_build.py sculpt198k arm > logs/t2_sculpt198k_arm.log 2>&1 || echo "T2 sculpt198k FAILED"
for f in socket_arm sculpt3k_arm; do
  ./run_blender.sh "$W/tmp/$f.blend" tests/t2b_reopen.py "$W/results/t2_reopen_${f}_blender.json" > logs/t2_reopen_${f}_blender.log 2>&1 || echo "reopen $f plain FAILED"
  $R "$W/tmp/$f.blend" tests/t2b_reopen.py "$W/results/t2_reopen_${f}_bfa.json" > logs/t2_reopen_${f}_bfa.log 2>&1 || echo "reopen $f bfa FAILED"
done
$R blend/torso_socket.blend tests/t3_module.py > logs/t3_module.log 2>&1 || echo "T3 FAILED"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W/tests/t4_launcher_dryrun.ps1" > logs/t4.log 2>&1 || echo "T4 FAILED"
./tests/run_review_rerun.sh > logs/review_rerun.log 2>&1
python tests/summarize.py > logs/summary.log 2>&1
grep -h -E "^T[1-4]" logs/*.log | cut -c1-200 | head -40
echo "run_all done"
