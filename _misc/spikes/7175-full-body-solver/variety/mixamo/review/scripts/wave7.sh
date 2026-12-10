#!/bin/bash
RV=$PUPPET_WORK/variety/mixamo/review
FK=$RV/../rig/mixamo__biped_light_FK.blend; IK=$RV/../rig/mixamo__biped_light_IKstored_original.blend; S=$RV/scripts/rvw_rv.py; M0=$RV/../maps/mixamo_puppet.json; M3=$RV/maps/mx_minbend3.json
export PUPPET_CODE=$RV/code_patch
RVW_MID_CARRY=1 bash $RV/scripts/rr.sh w7_limb $FK $S mixamo $RV/out/w7_limb tasks map=$M3 t17=1 tag=limb &
RVW_MID_CARRY=1 PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300 bash $RV/scripts/rr.sh w7_limbmlo $FK $S mixamo $RV/out/w7_limbmlo tasks map=$M3 t17=1 tag=limbmlo &
bash $RV/scripts/rr.sh w7_sess $FK $S mixamo $RV/out/w7_sess long,handpose,autokey map=$M0 tag=sess &
bash $RV/scripts/rr.sh w7_ik $IK $S mixamo $RV/out/w7_ik handpose,harm,long map=$M0 mode=keep tag=ik &
wait
RVW_MID_CARRY=1 bash $RV/scripts/rr.sh w7_limbx $FK $S mixamo $RV/out/w7_limb tasks map=$M3 set=x tag=limbx &
RVW_MID_CARRY=1 PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300 bash $RV/scripts/rr.sh w7_limbmlox $FK $S mixamo $RV/out/w7_limbmlo tasks map=$M3 set=x keepP=X05 tag=limbmlox &
RVW_MID_CARRY=1 bash $RV/scripts/rr.sh w7_limbh $FK $S mixamo $RV/out/w7_limb knee,harm,revisit map=$M3 tag=limbh &
bash $RV/scripts/rr.sh w7_ikt $IK $S mixamo $RV/out/w7_ik tasks map=$M0 mode=keep only=T02,T09,T14,T16 tag=ikt &
wait
