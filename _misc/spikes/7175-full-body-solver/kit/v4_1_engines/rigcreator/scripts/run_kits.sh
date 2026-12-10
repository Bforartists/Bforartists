#!/bin/bash
# Runs the whole kits one after the other. Each in its own folder under kits/.
B=$PUPPET_WORK/puppet-round
W=$B/v4_1_engines/rigcreator
RIG=$W/rig/rigcreator__biped_light.blend
mkdir -p $W/kits
$B/v4_1/code/run_kit.sh $RIG $W/maps/rigcreator__biped_light__spine1.json $W/kits/v4_1_spine1 3 > $W/logs/kit_v4_1_spine1.out 2>&1
$B/v4_1/code/run_kit.sh $RIG $W/maps/rigcreator__biped_light__tester.json $W/kits/v4_1_tester 3 > $W/logs/kit_v4_1_tester.out 2>&1
$B/v3/code/run_kit.sh $RIG $W/maps/rigcreator__biped_light__spine1.json $W/kits/v3_spine1 3 > $W/logs/kit_v3_spine1.out 2>&1
$B/v3/code/run_kit.sh $RIG $W/maps/rigcreator__biped_light__tester.json $W/kits/v3_tester 3 > $W/logs/kit_v3_tester.out 2>&1
echo done > $W/logs/kits_done.txt
