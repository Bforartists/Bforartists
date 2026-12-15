#!/bin/bash
# review point 6: the seven held-out shapes of the review (review/heldout3), round 1, round 2 (builder) and the review's patched copy: chains + verdicts, pose test, puppet map
cd "$(dirname "$0")"
H=frog,lizard,mannequin,elephant,seal,eagle,ant
./run_bfa.sh tests/rv_chains.py --code r1 --names $H --tag h3_r1 --rawset r1 > logs/h3_chains_r1.log 2>&1 &
./run_bfa.sh tests/rv_chains.py --code r2 --names $H --tag h3_r2 --rawset r2 > logs/h3_chains_r2.log 2>&1 &
wait
./run_bfa.sh tests/rv_chains.py --code patched --names $H --tag h3_p --rawset r2 > logs/h3_chains_p.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r1 --names $H --tag h3pose_r1 > logs/h3_pose_r1.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r2 --names $H --tag h3pose_r2 > logs/h3_pose_r2.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code patched --names $H --tag h3pose_p > logs/h3_pose_p.log 2>&1 &
wait
(cd tests && python rv_score.py h3_r1 h3_r2 h3_p > ../results/score_h3.txt 2>&1)
python tests/cmp_chains.py h3_r1 h3_r2 h3_p > results/h3_chain_table.txt
./run_puppet_all.sh puppet_h3_r2 r2 frog lizard mannequin elephant seal eagle ant > logs/h3_puppet_r2.log 2>&1
./run_puppet_all.sh puppet_h3_r1 r1 frog lizard mannequin elephant seal eagle ant > logs/h3_puppet_r1.log 2>&1
echo H3 DONE > logs/h3_done.txt
