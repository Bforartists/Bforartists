#!/bin/bash
# run_groups.sh SCRIPT TAG [more args]: the 28 shapes in 3 parallel groups (Bforartists headless), logs in logs/
R="$RIG_WORK/wp_l_quickrig/7301_quick_rig/review"
S="$1"; TAG="$2"; shift 2
G1="tentacle,snake_coiled,tail_fluffy,hose_loop,octopus,starfish,glove_hand,tree_bare_dense,giraffe,gingerbread"
G2="cactus,teddy_biped,balloon_dog,lamp_desk,scarf_ribbon,duck_rubber,duck_rubber_lowpoly,tentacle_open,robot_arm_blocks,tree_bare,tree_bare_shells"
G3="flower_stalk,palm_tree,squid,bicycle_frame,wrench,boot_open,dragon"
i=0
for G in $G1 $G2 $G3; do i=$((i+1)); "$R/run_bfa.sh" "$S" --names "$G" --tag "$TAG" "$@" > "$R/logs/${TAG}_g$i.txt" 2>&1 & done
wait
grep -h "^RESULT" "$R/logs/${TAG}_g"*.txt | sort
grep -h -E "Error|Traceback" "$R/logs/${TAG}_g"*.txt | head -5
