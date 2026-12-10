#!/bin/bash
RV=$PUPPET_WORK/variety/mixamo/review
FK=$RV/../rig/mixamo__biped_light_FK.blend; S=$RV/scripts/det_trunk.py
export PUPPET_CODE=$RV/code_patch; mkdir -p $RV/out/det
r() { env RVW_OUT=$RV/out/det/$1.json $3 bash $RV/scripts/rr.sh det_$1 $FK $S $2 $1 & }
r nhh $RV/maps/mx_nohiphold.json "X=0"; r nhh_mlo $RV/maps/mx_nohiphold.json "PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300"; r nhh_nh $RV/maps/mx_nohiphold.json "RVW_NO_TRUNK_HOLD=1"; r nhh_mlo_nh $RV/maps/mx_nohiphold.json "PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300 RVW_NO_TRUNK_HOLD=1"; wait
r anhh_mlo $RV/maps/mx_anat_nohiphold.json "PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300"; r anhh_mlo_nh $RV/maps/mx_anat_nohiphold.json "PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300 RVW_NO_TRUNK_HOLD=1"; r anhh_mlo3_nh $RV/maps/mx_anat_nohiphold.json "PUPPET_TUNING=1 PUPPET_M_LO=30,10,30,300 RVW_NO_TRUNK_HOLD=1"; wait
