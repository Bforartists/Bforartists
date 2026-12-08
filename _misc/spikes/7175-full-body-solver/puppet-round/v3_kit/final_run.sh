#!/bin/bash
# the reference run: v3 code + v3 map (whole kit), v3 code + v2 map and v2 frozen code + v2 map (rig-level tests), reviewer's scripts on v3 code
V=<work>/v3_kit; RIG=<rigs>/rigify__biped_light.blend
export PYTHONDONTWRITEBYTECODE=1
rt() { # rt <label> <codedir> <map> <outdir> <test>
  mkdir -p $V/results/$4 $V/logs/$4
  WORK=$V TAG=$1_$5 PUPPET_CODE=$2 $V/code/run_bfa.sh $RIG $V/code/rig_tests.py $5 $3 $V/results/$4 $V/tmp > $V/logs/$4/$5.log 2>&1; echo "exit $? $4 $5"; }
( for t in touch pinned memory keep stretch drift magnet; do rt B $V/code $V/code/maps/rigify__biped_light__v2map.json v3code_v2map $t & done; wait ) &
( for t in touch pinned memory keep stretch drift magnet; do rt C <work>/v2/code <work>/v2/code/maps/rigify__biped_light.json v2frozen $t & done; wait ) &
$V/code/run_kit.sh $RIG $V/code/maps/rigify__biped_light.json $V ${PARA:-3}
wait
echo "ALL DONE"
