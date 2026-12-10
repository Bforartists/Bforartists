#!/bin/bash
RV=$PUPPET_WORK/variety/mixamo/review
FK=$RV/../rig/mixamo__biped_light_FK.blend; S=$RV/scripts/rvw_rv.py; M0=$RV/../maps/mixamo_puppet.json; MC=$RV/maps/mx_candidate.json
RG=$PUPPET_WORK/kit/v5_3/review/rigs/rigify_light.blend
export PUPPET_CODE=$RV/code_patch
CAND="PUPPET_TUNING=1 PUPPET_M_LO=30,10,30,300 RVW_MID_CARRY=1"
bash $RV/scripts/rr.sh w6_base $FK $S mixamo $RV/out/w6_base tasks map=$M0 t17=1 keepP=T02,T09,T16 tag=base &
env $CAND bash $RV/scripts/rr.sh w6_cand $FK $S mixamo $RV/out/w6_cand tasks map=$MC t17=1 keepP=T02,T09,T16,T14 tag=cand &
bash $RV/scripts/rr.sh w6_rig $RG $S rigify $RV/out/w6_rig tasks t17=1 tag=rig &
wait
bash $RV/scripts/rr.sh w6_basex $FK $S mixamo $RV/out/w6_base tasks map=$M0 set=x keepP=X05,X07 tag=basex &
env $CAND bash $RV/scripts/rr.sh w6_candx $FK $S mixamo $RV/out/w6_cand tasks map=$MC set=x keepP=X05,X07 tag=candx &
env $CAND bash $RV/scripts/rr.sh w6_candh $FK $S mixamo $RV/out/w6_cand knee,harm,revisit map=$MC tag=candh &
wait
