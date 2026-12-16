#!/bin/bash
# run_puppet_all.sh TAG CODE: make rigged files with the operator (code r1|r2) for the 7 shapes and run the Puppet map test (t5_puppet.py) on each
R="$RIG_WORK/wp_l_quickrig/7301_round2"
TAG=$1; CODE=$2; shift 2
for m in ${@:-teddy_biped trex giraffe balloon_dog octopus duck_rubber tree_bare}; do
  ./run_bfa.sh tests/rv_make_rigged.py --code $CODE --mesh $m 2>&1 | grep -a "SAVED\|Error" | cut -c1-100
  ./run_bfa.sh -f $R/blend_rigged/${m}_${CODE}_rig.blend tests/t5_puppet.py --out $R/results/$TAG 2>&1 | grep -a "RESULT\|FAIL\|Error" | cut -c1-420
done
