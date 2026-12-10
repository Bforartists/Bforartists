#!/bin/bash
RV=$PUPPET_WORK/variety/quadruped/review; Q=$PUPPET_WORK/variety/quadruped
cd $RV; D=$RV/rigs/dog_plain.blend
scripts/run.sh s_hand $D $RV/scripts/qvw_r.py plain $RV/out/session_hand session map=$Q/maps/dog_plain.json tag=session
scripts/run.sh s_auto2 $D $RV/scripts/qvw_r.py auto $RV/out/session_auto2 session map=$RV/maps/dog_auto2.json tag=session
echo BAT5_DONE
