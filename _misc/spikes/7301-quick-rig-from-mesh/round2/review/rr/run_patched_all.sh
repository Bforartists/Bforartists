#!/bin/bash
# review: the patched copy on everything: chains + verdicts (38 shapes and the 7 held-out), pose test, puppet map on the 8 builder shapes and the 7 held-out
cd "$(dirname "$0")"
ALL=$(cat tests/all38.txt)
H=frog,lizard,mannequin,elephant,seal,eagle,ant
./run_bfa.sh tests/rv_chains.py --code patched --names all38 --tag f_p --rawset r2 > logs/chains_p.log 2>&1 &
./run_bfa.sh tests/rv_chains.py --code patched --names $H --tag h3_p --rawset r2 > logs/h3_chains_p.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code patched --names $ALL --tag rvpose_p > logs/rvpose_p.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code patched --names $H --tag h3pose_p > logs/h3_pose_p.log 2>&1 &
./run_puppet_all.sh puppet_h3_p patched frog lizard mannequin elephant seal eagle ant > logs/h3_puppet_p.log 2>&1 &
./run_puppet_all.sh puppet_p patched > logs/puppet_p.log 2>&1 &
wait
(cd tests && python rv_score.py f_r2 f_p > ../results/score_f_r2_p.txt 2>&1)
(cd tests && python rv_score.py h3_r1 h3_r2 h3_p > ../results/score_h3.txt 2>&1)
python tests/cmp_chains.py f_r2 f_p > results/R2_chain_table_p.txt
python tests/cmp_chains.py h3_r1 h3_r2 h3_p > results/h3_chain_table.txt
echo PATCHED DONE > logs/patched_done.txt
