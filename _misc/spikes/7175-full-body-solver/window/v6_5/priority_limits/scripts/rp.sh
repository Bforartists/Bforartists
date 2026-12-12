#!/bin/bash
# K1: rp.sh <label> <code dir> <plain|rigify> <tests> [k=v ...]  (the review's rp.sh, paths moved to priority_limits; out in out/<label>/). Env passes through (PUPPET_PRIORITY etc.)
P=$PUPPET_WORK/window/v6_5/priority_limits
LB=$1; KIT=$2; RG=$3; TS=$4; shift 4
O=$P/out/$LB; mkdir -p $O $P/logs
if [ $RG == plain ]; then BL=$P/rigs/plain_A.blend; MA=""; IT=1.7; else BL=$P/rigs/rigify__biped_light.blend; MA="map=$KIT/maps/rigify__biped_light__readorg.json"; IT=1.15; fi
TG=${LB}_$RG; rm -rf $P/tmp/$TG; mkdir -p $P/tmp/$TG/ures; cp $BL $P/tmp/$TG/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$P/tmp/$TG/ures TEMP=$P/tmp/$TG TMP=$P/tmp/$TG PUPPET_CODE=$KIT
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $P/tmp/$TG/rig.blend --python-exit-code 1 --python ${DH:-$P/scripts/rp63.py} -- $RG $O $TS mode=fk t17=1 tag=$RG clock=sim itms=$IT ovms=0 wbms=2.0 $MA "$@" > $P/logs/$TG.log 2>&1
echo "exit $? $TG"; rm -rf $P/tmp/$TG
