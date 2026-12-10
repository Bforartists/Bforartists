#!/bin/bash
# v2-style steps on the tester map (fit, hold) for both versions, each with its own code folder
V=$PUPPET_WORK/puppet-round; W=$V/v4_1_engines/arp; RIG=$PUPPET_RIGS/arp__biped_light.blend
export PYTHONDONTWRITEBYTECODE=1
H() { code=$1; tag=$2; shift 2; mkdir -p $W/results/$tag $W/tmp/$tag; WORK=$W TAG=$tag bash $code/run_bfa.sh $RIG $code/run_headless.py $1 $W/maps/arp__tester.json $W/results/$tag $W/tmp/$tag "${@:2}" > $W/logs/$tag.log 2>&1; echo "exit $? $tag"; }
H $V/v4_1/code v41_tester_fit fit --stretch both &
H $V/v3/code v3_tester_fit fit --stretch both &
H $V/v4_1/code v41_tester_hold hold --stretch both &
H $V/v3/code v3_tester_hold hold --stretch both &
wait; echo batch5 done
