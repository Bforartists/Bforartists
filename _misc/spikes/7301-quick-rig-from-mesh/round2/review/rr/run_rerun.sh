#!/bin/bash
# run_rerun.sh: the builder's run_final.sh, re-run in the review harness on an unchanged copy of the builder's add-on (rr/handover = code r2) and round 1 (rr/code_r1).
# Differences to run_final.sh: results stay in rr/ (nothing is copied into the hand-over), raw centre lines are computed fresh (rr/raw), the r1 chain run is re-made too.
cd "$(dirname "$0")"
ALL=$(cat tests/all38.txt)
./run_bfa.sh tests/rv_chains.py --code r1 --names all38 --tag f_r1 --rawset r1 > logs/final_chains_r1.log 2>&1 &
./run_bfa.sh tests/rv_chains.py --code r2 --names all38 --tag f_r2 --rawset r2 > logs/final_chains.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r2 --names $ALL --tag pose_final > logs/final_pose.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r1 --names $ALL --tag pose_r1 > logs/final_pose_r1.log 2>&1 &
wait
./run_bfa.sh tests/r2_pose.py --code r2 --names $ALL --tag pose_f_CENTRE --opts '{"limb_start":"CENTRE"}' > logs/final_pose_centre.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r2 --names $ALL --tag pose_f_CONNECTOR --opts '{"limb_start":"CONNECTOR"}' > logs/final_pose_connector.log 2>&1 &
./run_bfa.sh tests/r2_checks.py --code r2 --names tentacle,duck_rubber,octopus,tree_bare_shells,lamp_desk,teddy_biped,chair,glove_hand > logs/final_checks.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r2 --names lamp_desk,chair,robot_arm_blocks --weights RIGID --tag piece_r2 > logs/final_piece_pose.log 2>&1 &
wait
(cd tests && python rv_score.py f_r1 f_r2 > ../results/score_f_r1_r2.txt 2>&1)
python tests/cmp_chains.py f_r1 f_r2 > results/R2_chain_table.txt
./run_bfa.sh tests/r2_pose.py --code r1 --names lamp_desk,chair,robot_arm_blocks --weights RIGID --tag piece_r1 > logs/final_piece_pose_r1.log 2>&1
for t in det_r2_0.2 det_r2_0.6 det_r2_0.9; do d=${t#det_r2_}; ./run_bfa.sh tests/rv_chains.py --code r2 --names duck_rubber,teddy_biped,tree_bare,glove_hand,octopus --tag $t --rawset r2d --opts "{\"detail\": $d}" > logs/final_$t.log 2>&1; done
echo RERUN DONE > logs/rerun_done.txt
