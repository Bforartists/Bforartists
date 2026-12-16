#!/bin/bash
# Re-runs the independent review's checks r3, r6, r7, r10 (copies of its scripts with the paths changed; the review folder is only read)
# against the final code. Results in results/review_rerun/results, logs in results/review_rerun/logs.
cd "$(dirname "$0")/.."
R=./run_bfa.sh; S=tests/review_copy; T=blend/torso_socket.blend; M=../../split/meshes; L=results/review_rerun/logs
$R $T $S/r3_build.py socket front_ortho arm r3_socket_front_arm.blend > $L/r3_socket_front.log 2>&1
$R $T $S/r3_build.py socket turn30_p25 arm > $L/r3_socket_turn30.log 2>&1
$R $T $S/r3_build.py socket high_p5 arm > $L/r3_socket_high.log 2>&1
$R $T $S/r3_build.py socket front_ortho chain2 > $L/r3_socket_chain2.log 2>&1
$R $T $S/r3_build.py socket front_ortho chain3 > $L/r3_socket_chain3.log 2>&1
$R $T $S/r3_build.py miss > $L/r3_miss.log 2>&1
$R $T $S/r3_build.py pose_mode > $L/r3_pose_mode.log 2>&1
$R $T $S/r3_build.py undo > $L/r3_undo.log 2>&1
$R $M/mesh__biped_light.blend $S/r3_build.py bare2 r3_bare2.blend > $L/r3_bare2.log 2>&1
$R $M/mesh__body_female_stylized.blend $S/r3_build.py apose > $L/r3_apose.log 2>&1
$R $M/mesh__biped_light.blend $S/r3_build.py fail > $L/r3_fail.log 2>&1
$R $M/mesh__biped_light.blend $S/r3_build.py parent_restore > $L/r3_parent_restore.log 2>&1
$R blend/Arm-Sculpt-CC0.blend $S/r3_build.py sculpt 3k r3_sculpt3k.blend > $L/r3_sculpt3k.log 2>&1
$R blend/Arm-Sculpt-CC0.blend $S/r3_build.py sculpt 198k > $L/r3_sculpt198k.log 2>&1
$R $T $S/r6_ik_checks.py stand_left > $L/r6_stand_left.log 2>&1
for s in biped_light biped_heavy body_female_stylized body_male_stylized; do $R $M/mesh__$s.blend $S/r6_ik_checks.py build $s > $L/r6_build_$s.log 2>&1; done
$R $T $S/r7_module.py > $L/r7_module.log 2>&1
$R $T $S/r10_fail_late.py > $L/r10_fail_late.log 2>&1
$R $T $S/p0_undo_probe.py > $L/p0_undo_probe.log 2>&1
echo "review rerun done"
