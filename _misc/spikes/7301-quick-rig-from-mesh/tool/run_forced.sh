#!/bin/bash
H="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
G1="tentacle snake_coiled tail_fluffy hose_loop octopus starfish glove_hand tree_bare_dense giraffe gingerbread"
G2="cactus teddy_biped balloon_dog lamp_desk scarf_ribbon duck_rubber duck_rubber_lowpoly tentacle_open robot_arm_blocks tree_bare tree_bare_shells"
G3="palm_tree squid bicycle_frame wrench boot_open dragon flower_stalk"
for shape in LIMBS BLOB; do
  tag=$(echo $shape | tr A-Z a-z)
  ("$H/run_group.sh" $tag "$G1" --fresh 1 --opts "{\"shape\":\"$shape\"}" > $H/logs/f_${tag}_1.txt 2>&1 &)
  ("$H/run_group.sh" $tag "$G2" --fresh 1 --opts "{\"shape\":\"$shape\"}" > $H/logs/f_${tag}_2.txt 2>&1 &)
  ("$H/run_group.sh" $tag "$G3" --fresh 1 --opts "{\"shape\":\"$shape\"}" > $H/logs/f_${tag}_3.txt 2>&1 &)
  # wait for this shape's groups
  while ! grep -q GROUPDONE $H/logs/f_${tag}_1.txt 2>/dev/null || ! grep -q GROUPDONE $H/logs/f_${tag}_2.txt 2>/dev/null || ! grep -q GROUPDONE $H/logs/f_${tag}_3.txt 2>/dev/null; do sleep 5; done
done
echo ALLFORCED > $H/logs/forced_done.txt
