#!/bin/bash
RV=$PUPPET_WORK/variety/quadruped/review
cd $RV
A=$RV/rigs/plain_A.blend; TT=T03,T05,T07,T11,T14,T16
scripts/run.sh b_auto2v2 $A $RV/scripts/rvw_map.py plain $RV/out/biped_auto2v2 tasks,carry tag=bt only=$TT,C map=$RV/maps/A_auto2.json
echo BAT4_DONE
