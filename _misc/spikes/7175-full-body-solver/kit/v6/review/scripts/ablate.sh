#!/bin/bash
# REVIEW v6: ablate.sh <mode bud|full> <kit> <rigs...>: the battery with one V6 change switched off at a time (kit tuning switches, PUPPET_TUNING=1)
RV=$PUPPET_WORK/kit/v6/review
MO=$1; KIT=$2; shift 2; RIGS="$@"
declare -A V
V[tun]=""
V[hard]="PUPPET_SOFT_LIMITS=0"
V[nomc]="PUPPET_MID_CARRY=0"
V[nodj]="PUPPET_DJ_EXEMPT=0"
V[shoff]="PUPPET_SHARED_DRAG=off"
V[nofc]="PUPPET_FRAME_CARRY_LIMB_ROOT=0"
V[notw]="PUPPET_TWIST_K=1 PUPPET_TWIST_K_NECK=1"
for v in ${VARS:-tun hard nomc nodj shoff nofc notw}; do
  ( export PUPPET_TUNING=1 ${V[$v]}; bash $RV/scripts/battery.sh ab${MO}_${KIT}_$v $KIT $MO $RIGS ) &
done
wait
