#!/bin/bash
RV=$PUPPET_WORK/variety/mixamo/review
FK=$RV/../rig/mixamo__biped_light_FK.blend; S=$RV/scripts/rvw_rv.py
export PUPPET_CODE=$RV/code_patch
run() { # tag map extra-env
  env $3 bash $RV/scripts/rr.sh w3x_$1 $FK $S mixamo $RV/out/w3_$1 tasks map=$2 set=x only=X05,X06 keepP=X05,X06 tag=x_$1 &
  env $3 bash $RV/scripts/rr.sh w3t_$1 $FK $S mixamo $RV/out/w3_$1 tasks map=$2 only=T11,T12 keepP=T11,T12 tag=t_$1 &
}
run base $RV/../maps/mixamo_puppet.json "X=0"; run sp08 $RV/maps/mx_spine08.json "X=0"; wait
run nohold $RV/../maps/mixamo_puppet.json "RVW_NO_TRUNK_HOLD=1"; run stiff $RV/maps/mx_stiff.json "X=0"; wait
run anat $RV/maps/mx_anat.json "X=0"; run anatnh $RV/maps/mx_anat.json "RVW_NO_TRUNK_HOLD=1"; wait
