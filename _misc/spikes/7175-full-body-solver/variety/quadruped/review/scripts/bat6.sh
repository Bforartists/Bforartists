#!/bin/bash
RV=$PUPPET_WORK/variety/quadruped/review
cd $RV
scripts/run.sh mk_dog3 $RV/rigs/dog_plain.blend $RV/scripts/make_auto2.py dog3 $RV/maps
scripts/run.sh mk_A3 $RV/rigs/plain_A.blend $RV/scripts/make_auto2.py A3 $RV/maps
A=$RV/rigs/plain_A.blend; TT=T03,T05,T07,T11,T14,T16
scripts/run.sh b_auto2v3 $A $RV/scripts/rvw_map.py plain $RV/out/biped_auto2v3 tasks,carry tag=bt only=$TT,C map=$RV/maps/A3_auto2.json
scripts/run.sh t_auto2v3 $RV/rigs/dog_plain.blend $RV/scripts/qvw_r.py auto $RV/out/auto2v3 tasks map=$RV/maps/dog3_auto2.json tag=tasks
echo BAT6_DONE
