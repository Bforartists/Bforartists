#!/bin/bash
# battery 2, sequential (one Bforartists at a time): tasks hand / auto2 / old auto with the anatomy report, Q2 reach variants, Q3 carrier, biped checks
RV=$PUPPET_WORK/variety/quadruped/review; Q=$PUPPET_WORK/variety/quadruped
CC=$RV/code_carrier
cd $RV
D=$RV/rigs/dog_plain.blend; H=$Q/maps/dog_plain.json
scripts/run.sh t_hand2 $D $RV/scripts/qvw_r.py plain $RV/out/hand2 tasks map=$H tag=tasks
scripts/run.sh t_auto2b $D $RV/scripts/qvw_r.py auto $RV/out/auto2b tasks map=$RV/maps/dog_auto2.json tag=tasks
scripts/run.sh t_auto1 $D $RV/scripts/qvw_r.py auto $RV/out/auto1 tasks map=$Q/maps/dog_plain_auto.json tag=tasks
scripts/run.sh r_hand $D $RV/scripts/qvw_r.py plain $RV/out/reach_hand reach map=$H tag=reach
scripts/run.sh r_K2 $D $RV/scripts/qvw_r.py plain $RV/out/reach_K2 reach map=$RV/maps/dog_hand_K2.json tag=reach
PUPPET_TUNING=1 PUPPET_M_LO=3,3,3,3 scripts/run.sh r_soft $D $RV/scripts/qvw_r.py plain $RV/out/reach_soft reach map=$H tag=reach
PUPPET_CODE=$CC scripts/run.sh r_carrier $D $RV/scripts/qvw_r.py plain $RV/out/reach_carrier reach map=$H tag=reach
scripts/run.sh r_auto2 $D $RV/scripts/qvw_r.py auto $RV/out/reach_auto2 reach map=$RV/maps/dog_auto2.json tag=reach
scripts/run.sh c_hand $D $RV/scripts/qvw_r.py plain $RV/out/carry_hand carry map=$H tag=carry carry=rigid
PUPPET_CODE=$CC scripts/run.sh c_carrier $D $RV/scripts/qvw_r.py plain $RV/out/carry_carrier carry map=$H tag=carry carry=rigid
PUPPET_CODE=$CC scripts/run.sh t_carrier $D $RV/scripts/qvw_r.py plain $RV/out/tasks_carrier tasks map=$H tag=tasks
A=$RV/rigs/plain_A.blend; TT=T03,T05,T07,T11,T14,T16
scripts/run.sh b_old $A $RV/scripts/rvw_map.py plain $RV/out/biped_old tasks,carry tag=bt only=$TT,C
scripts/run.sh b_auto2 $A $RV/scripts/rvw_map.py plain $RV/out/biped_auto2 tasks,carry tag=bt only=$TT,C map=$RV/maps/A_auto2.json
PUPPET_CODE=$CC scripts/run.sh b_carrier $A $RV/scripts/rvw_map.py plain $RV/out/biped_carrier tasks,carry tag=bt only=$TT,C
echo BAT2_DONE
