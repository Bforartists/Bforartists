#!/bin/bash
# run_all_tag.sh TAG 'OPTS-JSON'  - all 28 meshes in 3 parallel groups (one process per mesh), waits for the end
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
TAG="$1"; OPTS="$2"
G1="tentacle snake_coiled tail_fluffy hose_loop octopus starfish glove_hand tree_bare_dense giraffe gingerbread"
G2="cactus teddy_biped balloon_dog lamp_desk scarf_ribbon duck_rubber duck_rubber_lowpoly tentacle_open robot_arm_blocks tree_bare tree_bare_shells"
G3="palm_tree squid bicycle_frame wrench boot_open dragon flower_stalk"
rm -f $H/logs/${TAG}_g*.txt
"$H/run_group.sh" $TAG "$G1" --fresh 1 --opts "$OPTS" > $H/logs/${TAG}_g1.txt 2>&1 &
"$H/run_group.sh" $TAG "$G2" --fresh 1 --opts "$OPTS" > $H/logs/${TAG}_g2.txt 2>&1 &
"$H/run_group.sh" $TAG "$G3" --fresh 1 --opts "$OPTS" > $H/logs/${TAG}_g3.txt 2>&1 &
wait
echo done > $H/logs/${TAG}_done.txt
