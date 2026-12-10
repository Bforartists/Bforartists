#!/bin/bash
# sequential: hand map (tester's, rerun) then the reviewer's auto2 map, 13 tasks, routes A,B
RV=$PUPPET_WORK/variety/quadruped/review; Q=$PUPPET_WORK/variety/quadruped
cd $RV
scripts/run.sh t_hand $RV/rigs/dog_plain.blend $RV/scripts/qvw_r.py plain $RV/out/hand tasks map=$Q/maps/dog_plain.json tag=tasks
scripts/run.sh t_auto2 $RV/rigs/dog_plain.blend $RV/scripts/qvw_r.py auto $RV/out/auto2 tasks map=$RV/maps/dog_auto2.json tag=tasks
echo BAT1_DONE
