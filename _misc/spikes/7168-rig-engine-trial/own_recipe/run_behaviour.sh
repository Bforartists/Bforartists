#!/bin/bash
P=<work>/own_recipe; S=<rigs>/
cd $P
./run.sh $S/rigify__leg_single.blend $P/test_behaviour.py $P/configs/adapter_rigify_leg.json $P/results/behaviour/rigify_leg.json 2>&1 | grep -E "DONE|Error|Trace"
./run.sh $S/rigify__biped_light.blend $P/test_behaviour.py $P/configs/adapter_rigify_arm.json $P/results/behaviour/rigify_arm.json 2>&1 | grep -E "DONE|Error|Trace"
for sw in zero drv; do
 ./run.sh $P/blend/own2__leg_single__$sw.blend $P/test_behaviour.py $P/configs/adapter_own2_leg_$sw.json $P/results/behaviour/own2_leg_$sw.json 2>&1 | grep -E "DONE|Error|Trace"
 ./run.sh $P/blend/own2__arm__$sw.blend $P/test_behaviour.py $P/configs/adapter_own2_arm_$sw.json $P/results/behaviour/own2_arm_$sw.json 2>&1 | grep -E "DONE|Error|Trace"
done
for k in leg_L leg_R arm_L arm_R; do
 ./run.sh $P/blend/own2__biped__drv.blend $P/test_behaviour.py $P/configs/adapter_own2_biped_$k.json $P/results/behaviour/own2_biped_$k.json 2>&1 | grep -E "DONE|Error|Trace"
done
./run.sh <work>/own_recipe/v1_first_build/own__leg_single.blend $P/test_behaviour.py $P/configs/adapter_own_v1_leg.json $P/results/behaviour/own_v1_leg_negative_control.json 2>&1 | grep -E "DONE|Error|Trace"
