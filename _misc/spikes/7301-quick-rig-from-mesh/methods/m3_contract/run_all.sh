#!/bin/bash
# run_all.sh - every test mesh, default parameters, one Bforartists process per mesh (a crash loses one mesh only)
cd "$(dirname "$0")"
for n in duck_rubber tree_bare tree_bare_shells tree_bare_dense tentacle snake_coiled tail_fluffy hose_loop octopus starfish glove_hand cactus teddy_biped balloon_dog flower_stalk lamp_desk scarf_ribbon duck_rubber_lowpoly tentacle_open robot_arm_blocks; do
  ./run_bfa.sh run_all.py $n 2>&1 | grep -E "^$n |Error|Traceback" 
done
