#!/bin/bash
# all R3 build cases, headless; logs in review/logs, results in review/results
cd "$(dirname "$0")/.."
R=./scripts/run.sh
T=../blend/torso_socket.blend
$R bfa $T scripts/r3_build.py socket turn30_p25 arm > logs/r3_socket_turn30.log 2>&1
$R bfa $T scripts/r3_build.py socket high_p5 arm > logs/r3_socket_high.log 2>&1
$R bfa $T scripts/r3_build.py socket front_ortho chain2 > logs/r3_socket_chain2.log 2>&1
$R bfa $T scripts/r3_build.py socket front_ortho chain3 > logs/r3_socket_chain3.log 2>&1
$R bfa $T scripts/r3_build.py miss > logs/r3_miss.log 2>&1
$R bfa $T scripts/r3_build.py pose_mode > logs/r3_pose_mode.log 2>&1
$R bfa $T scripts/r3_build.py undo > logs/r3_undo.log 2>&1
$R bfa ../../../split/meshes/mesh__biped_light.blend scripts/r3_build.py bare2 r3_bare2.blend > logs/r3_bare2.log 2>&1
$R bfa ../../../split/meshes/mesh__body_female_stylized.blend scripts/r3_build.py apose > logs/r3_apose.log 2>&1
$R bfa ../../../split/meshes/mesh__biped_light.blend scripts/r3_build.py fail > logs/r3_fail.log 2>&1
$R bfa ../blend/Arm-Sculpt-CC0.blend scripts/r3_build.py sculpt 3k r3_sculpt3k.blend > logs/r3_sculpt3k.log 2>&1
$R bfa ../blend/Arm-Sculpt-CC0.blend scripts/r3_build.py sculpt 198k > logs/r3_sculpt198k.log 2>&1
echo r3 done
