#!/bin/bash
RV=$PUPPET_WORK/variety/mixamo/review
FK=$RV/../rig/mixamo__biped_light_FK.blend; MAP=$RV/../maps/mixamo_puppet.json; S=$RV/scripts/rvw_rv.py
export PUPPET_CODE=$RV/code_patch
bash $RV/scripts/rr.sh w2_base $FK $S mixamo $RV/out/w2_base knee,revisit,harm map=$MAP tag=base &
RVW_BIAS_DEG=12 bash $RV/scripts/rr.sh w2_b12 $FK $S mixamo $RV/out/w2_b12 knee,revisit,harm map=$MAP tag=b12 &
RVW_BIAS_DEG=20 bash $RV/scripts/rr.sh w2_b20 $FK $S mixamo $RV/out/w2_b20 knee,revisit,harm map=$MAP tag=b20 &
bash $RV/scripts/rr.sh w2_min3 $FK $S mixamo $RV/out/w2_min3 knee,revisit,harm map=$RV/maps/mx_minbend3.json tag=min3 &
wait
RVW_MID_CARRY=1 bash $RV/scripts/rr.sh w2_mc $FK $S mixamo $RV/out/w2_mc knee map=$MAP tag=mc &
RVW_MID_CARRY=1 bash $RV/scripts/rr.sh w2_mct $FK $S mixamo $RV/out/w2_mct tasks map=$MAP only=T14,T15 keepP=T14,T15 tag=mct &
RVW_MID_CARRY=1 bash $RV/scripts/rr.sh w2_mcx $FK $S mixamo $RV/out/w2_mcx tasks map=$MAP set=x only=X04,X07 tag=mcx &
bash $RV/scripts/rr.sh w2_bx $FK $S mixamo $RV/out/w2_bx tasks map=$MAP set=x only=X04,X07 tag=bx &
wait
