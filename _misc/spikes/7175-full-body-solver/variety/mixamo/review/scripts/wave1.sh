#!/bin/bash
RV=$PUPPET_WORK/variety/mixamo/review
FK=$RV/../rig/mixamo__biped_light_FK.blend; MAP=$RV/../maps/mixamo_puppet.json; S=$RV/scripts/rvw_rv.py
export PUPPET_CODE=$RV/code_patch
T="only=T01,T02,T08,T09,T14,T15 keepP=T02,T09,T14,T15 t17=0"
bash $RV/scripts/rr.sh w1_base $FK $S mixamo $RV/out/w1_base tasks,knee,revisit map=$MAP $T tag=base &
RVW_BIAS_DEG=12 bash $RV/scripts/rr.sh w1_b12 $FK $S mixamo $RV/out/w1_b12 tasks,knee,revisit map=$MAP $T tag=b12 &
RVW_BIAS_DEG=20 bash $RV/scripts/rr.sh w1_b20 $FK $S mixamo $RV/out/w1_b20 tasks,knee,revisit map=$MAP $T tag=b20 &
bash $RV/scripts/rr.sh w1_min3 $FK $S mixamo $RV/out/w1_min3 tasks,knee,revisit map=$RV/maps/mx_minbend3.json $T tag=min3 &
wait
