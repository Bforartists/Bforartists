#!/bin/bash
# run_final.sh: every number of FINDINGS_R2.md from the final code (handover/bfa_quick_rig). Run from this folder. Logs in logs/final_*.log
cd "$(dirname "$0")"
ALL=$(cat tests/all38.txt)
rm -rf results/f_r2 results/pose_final_AUTO results/pose_f_CENTRE_AUTO results/pose_f_CONNECTOR_AUTO results/piece_r2_AUTO results/r4_r2 results/puppet_r2
./run_bfa.sh tests/rv_chains.py --code r2 --names all38 --tag f_r2 --rawset r2 > logs/final_chains.log 2>&1
(cd tests && python rv_score.py f_r2 > ../results/score_f_r2.txt 2>&1)
python tests/cmp_chains.py f_r1 f_r2 > results/R2_chain_table.txt
./run_bfa.sh tests/r2_pose.py --code r2 --names $ALL --tag pose_final > logs/final_pose.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r2 --names $ALL --tag pose_f_CENTRE --opts '{"limb_start":"CENTRE"}' > logs/final_pose_centre.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r2 --names $ALL --tag pose_f_CONNECTOR --opts '{"limb_start":"CONNECTOR"}' > logs/final_pose_connector.log 2>&1 &
./run_bfa.sh tests/r2_checks.py --code r2 --names tentacle,duck_rubber,octopus,tree_bare_shells,lamp_desk,teddy_biped,chair,glove_hand > logs/final_checks.log 2>&1 &
wait
./run_bfa.sh tests/r2_pose.py --code r2 --names lamp_desk,chair,robot_arm_blocks --weights RIGID --tag piece_r2 > logs/final_piece_pose.log 2>&1
./run_bfa.sh tests/r2_pose.py --code r1 --names lamp_desk,chair,robot_arm_blocks --weights RIGID --tag piece_r1 > logs/final_piece_pose_r1.log 2>&1
for m in duck_rubber octopus teddy_biped tentacle tree_bare; do ./run_bfa.sh tests/rv_make_rigged.py --code r2 --mesh $m > /dev/null 2>&1; cp blend_rigged/${m}_r2_rig.blend handover/blend/rigged/${m}_rig.blend; done
./run_puppet_all.sh puppet_r2 r2 > logs/final_puppet.log 2>&1
for m in tentacle duck_rubber teddy_biped lamp_desk tree_bare_shells chair; do ./run_bfa.sh tests/r2_plain_save.py --mesh $m > /dev/null 2>&1; done
export BLENDER_USER_RESOURCES="$PWD/run/plainuser" TEMP="$PWD/tmp" TMP="$PWD/tmp"
for m in tentacle duck_rubber teddy_biped lamp_desk tree_bare_shells chair; do "$BLENDER" -b --factory-startup --python-exit-code 1 --python tests/t4_plain_check.py -- --mesh $m --work "$PWD" 2>&1 | grep -a "PLAIN"; done > results/plain_check.txt
./run_bfa.sh tests/r2_modes.py > logs/final_modes.log 2>&1
for t in det_r2_0.2 det_r2_0.6 det_r2_0.9; do d=${t#det_r2_}; ./run_bfa.sh tests/rv_chains.py --code r2 --names duck_rubber,teddy_biped,tree_bare,glove_hand,octopus --tag $t --rawset r2d --opts "{\"detail\": $d}" > logs/final_$t.log 2>&1; done
echo FINAL DONE > logs/final_done.txt
