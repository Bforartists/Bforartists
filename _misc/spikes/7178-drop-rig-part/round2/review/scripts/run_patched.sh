#!/bin/bash
# re-runs the affected checks on review/code_patched (RV_CODE), results with the suffix _patched
cd "$(dirname "$0")/.."
export RV_CODE="$RIG_WORK/7178_drop_part_v2/review/code_patched"
R=./scripts/run.sh; T=../blend/torso_socket.blend; L=../../../split/meshes/mesh__biped_light.blend
run() { name=$1; shift; $R bfa "$@" > logs/p_$name.log 2>&1; echo "$name: $(grep -c Traceback logs/p_$name.log) tracebacks"; }
run fail $L scripts/r3_build.py fail
run miss $T scripts/r3_build.py miss
run chain2 $T scripts/r3_build.py socket front_ortho chain2
run chain3 $T scripts/r3_build.py socket front_ortho chain3
run socket_arm $T scripts/r3_build.py socket front_ortho arm
run bare2 $L scripts/r3_build.py bare2
run parent_restore $L scripts/r3_build.py parent_restore
run module $T scripts/r7_module.py
unset RV_CODE
$R bfa $L scripts/r3_build.py parent_restore > logs/r3_parent_restore.log 2>&1
echo patched done
