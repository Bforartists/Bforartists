#!/bin/bash
# review point 1: pose test with the extra follow_out measure on round 1, round 2 (builder) and the review's patched copy; chains of the patched copy
cd "$(dirname "$0")"
ALL=$(cat tests/all38.txt)
./run_bfa.sh tests/r2_pose.py --code r1 --names $ALL --tag rvpose_r1 > logs/rvpose_r1.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code r2 --names $ALL --tag rvpose_r2 > logs/rvpose_r2.log 2>&1 &
./run_bfa.sh tests/r2_pose.py --code patched --names $ALL --tag rvpose_p > logs/rvpose_p.log 2>&1 &
./run_bfa.sh tests/rv_chains.py --code patched --names all38 --tag f_p --rawset r2 > logs/chains_p.log 2>&1 &
wait
echo P1 DONE > logs/p1_done.txt
