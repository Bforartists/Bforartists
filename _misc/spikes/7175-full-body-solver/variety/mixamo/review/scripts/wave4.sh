#!/bin/bash
RV=$PUPPET_WORK/variety/mixamo/review
FK=$RV/../rig/mixamo__biped_light_FK.blend; S=$RV/scripts/det_trunk.py; M0=$RV/../maps/mixamo_puppet.json
export PUPPET_CODE=$RV/code_patch; mkdir -p $RV/out/det
r() { env RVW_OUT=$RV/out/det/$1.json $3 bash $RV/scripts/rr.sh det_$1 $FK $S $2 $1 & }
r base $M0 "X=0"; r stiffmap $RV/maps/mx_stiff.json "X=0"; r stiffmap_on $RV/maps/mx_stiff.json "RVW_USE_STIFF=1"; r base_on $M0 "RVW_USE_STIFF=1"; wait
r mlo_10_10 $M0 "PUPPET_TUNING=1 PUPPET_M_LO=10,10,300,300"; r mlo_30_10 $M0 "PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300"; r mlo_30_3 $M0 "PUPPET_TUNING=1 PUPPET_M_LO=30,3,300,300"; r anat $RV/maps/mx_anat.json "X=0"; wait
r anat_mlo $RV/maps/mx_anat.json "PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300"; r nohold $M0 "RVW_NO_TRUNK_HOLD=1"; r anat_mlo_nh $RV/maps/mx_anat.json "PUPPET_TUNING=1 PUPPET_M_LO=30,10,300,300 RVW_NO_TRUNK_HOLD=1"; r sp08 $RV/maps/mx_spine08.json "X=0"; wait
