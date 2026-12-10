#!/bin/bash
# runs every headless test and prints the one-line summaries. About 2 minutes.
V1="$(cd "$(dirname "$0")/.." && pwd)"
cd "$V1"
: > tests/out/SUMMARY.txt
for k in biped rigify tentacle; do tests/run_test.sh t1_cache $k | grep -E "FAIL|==" ; done | tee -a tests/out/SUMMARY.txt
for k in biped rigify tentacle; do tests/run_test.sh t2_invalidate $k | grep -E "FAIL|== " ; done | tee -a tests/out/SUMMARY.txt
for k in biped rigify; do tests/run_test.sh t3_paths $k | grep -E "FAIL|== " ; done | tee -a tests/out/SUMMARY.txt
for k in biped rigify; do tests/run_test.sh t4_manip $k | grep -E "FAIL|== " ; done | tee -a tests/out/SUMMARY.txt
for k in biped rigify; do tests/run_test.sh t5_zero $k | grep -E "FAIL|== " ; done | tee -a tests/out/SUMMARY.txt
for k in biped rigify tentacle; do tests/run_test.sh t6_draw $k | grep -E "FAIL|== " ; done | tee -a tests/out/SUMMARY.txt
for k in biped rigify tentacle; do tests/run_test.sh t7_launch_flow $k | grep -E "FAIL|== " ; done | tee -a tests/out/SUMMARY.txt
for k in biped rigify; do tests/run_test.sh t8_hittest $k | grep -E "FAIL|== " ; done | tee -a tests/out/SUMMARY.txt
tests/run_test.sh t9_pictures_data biped >/dev/null
python tests/plot_paths.py
tests/run_rigs_speed.sh > tests/out/t10_all.log 2>&1
