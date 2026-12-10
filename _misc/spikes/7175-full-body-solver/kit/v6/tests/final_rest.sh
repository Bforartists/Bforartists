#!/bin/bash
# final_rest.sh : everything except the biped battery, kit v6 (final code), run after the battery; 3 jobs at a time
source $PUPPET_WORK/kit/v6/tests/rigs6.sh
W=$PUPPET_WORK/puppet-round; V=$W/v6; CD=$V/code
mkdir -p $V/results/soft $V/results/trunk $V/results/chain $V/results/dog $V/results/fade6f
# 1: soft limits (v6) | trunk (v6) | chains
( bash $V/tests/soft_all.sh v6 $CD ) &
( bash $V/tests/trunk_all.sh v6 $CD ) &
( for B in T12 C1 C2; do bash $V/tests/run6.sh chf_$B $W/variety/tube/rig/$B.blend $CD $V/tests/t_chain6.py $V/results/chain/${B}_v6.json map=auto; done
  for T in A3.tip B3.tip; do bash $V/tests/run6.sh chfy_$T $W/variety/tube/rig/C4.blend $CD $V/tests/t_chain6.py $V/results/chain/C4_${T}_v6.json map=auto tip=$T tests=bend,wide; done
  bash $V/tests/run6.sh pc6 $W/variety/tube/rig/T12.blend $CD $V/tests/t_chain6.py $V/results/chain/T12_v6b.json map=auto tests=bend,wide caps=$V/pictures/caps/T12_v6.npz ) &
wait
# 2: dog | fade | automap plain | ik
( bash $V/tests/run6.sh mkdog $W/variety/quadruped/rig/dog_plain.blend $CD $V/tests/mkmap6.py $V/results/dog_auto6.json dog
  bash $V/tests/run6.sh dog6 $W/variety/quadruped/rig/dog_plain.blend $CD $V/tests/qvw6.py auto $V/results/dog/v6 tasks map=$V/results/dog_auto6.json tag=tasks routes=A,B ) &
( bash $V/tests/battery6.sh fade6f $CD plain fade ) &
( for A2 in 1 2; do bash $V/tests/battery6.sh am${A2}_v6 $CD plain tasks,carry only=T03,T07,T16,C routes=A,B automap=$A2; done
  bash $V/tests/battery6.sh am1_v53 $W/v5_3/code plain tasks,carry only=T03,T07,T16,C routes=A,B automap=1
  bash $V/tests/run6.sh ik_v6 $PUPPET_RIGS/rigify__biped_light.blend $CD $V/tests/t_ik6.py $V/results/ik_v6.json map=$CD/maps/rigify__biped_light__readorg.json ) &
wait
# 3: window headless tests
( bash $V/window_check/run_hl6.sh plain plain_v6 ) &
( bash $V/window_check/run_hl6.sh rigify rigify_v6 ) &
( bash $V/window_check/run_hl6.sh rigify rigify_v53 $V/window_check/code_v53 ) &
wait
echo FINAL_REST_DONE
