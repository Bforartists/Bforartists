#!/bin/bash
# run_pose_all.sh WEIGHTS [TAG] - t3_pose on all 28 meshes, 3 groups in parallel, one process per mesh
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
W="$1"; TAG="${2:-pose}"; EXTRA="$3"
G1="tentacle snake_coiled tail_fluffy hose_loop octopus starfish glove_hand giraffe gingerbread tree_bare_dense"
G2="cactus teddy_biped balloon_dog lamp_desk scarf_ribbon duck_rubber duck_rubber_lowpoly tentacle_open robot_arm_blocks tree_bare tree_bare_shells"
G3="palm_tree squid bicycle_frame wrench boot_open dragon flower_stalk"
run() { for n in $1; do "$H/run_bfa.sh" tests/t3_pose.py --names $n --weights $W --tag $TAG $EXTRA 2>&1 | grep -E "RESULT|Error|Trace|line [0-9]|Exception"; done; echo GROUPDONE; }
run "$G1" > $H/logs/${TAG}_${W}_g1.txt 2>&1 &
run "$G2" > $H/logs/${TAG}_${W}_g2.txt 2>&1 &
run "$G3" > $H/logs/${TAG}_${W}_g3.txt 2>&1 &
wait
echo done > $H/logs/${TAG}_${W}_done.txt
