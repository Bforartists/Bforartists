#!/bin/bash
# RK1: rr.sh <label> <code dir> <plain|rigify> <tests> [k=v ...]  copy of the builder's rp.sh, writing only under review/ (out/<label>, logs, tmp). Env passes through (PUPPET_PRIORITY etc.)
P=$PUPPET_WORK/window/v6_5/priority_limits; R=$P/review
LB=$1; KIT=$2; RG=$3; TS=$4; shift 4
O=$R/out/$LB; mkdir -p $O $R/logs
if [ $RG == plain ]; then BL=$P/rigs/plain_A.blend; MA=""; IT=1.7; else BL=$P/rigs/rigify__biped_light.blend; MA="map=$KIT/maps/rigify__biped_light__readorg.json"; IT=1.15; fi
TG=${LB}_$RG; rm -rf $R/tmp/$TG; mkdir -p $R/tmp/$TG/ures; cp $BL $R/tmp/$TG/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$R/tmp/$TG/ures TEMP=$R/tmp/$TG TMP=$R/tmp/$TG PUPPET_CODE=$KIT
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $R/tmp/$TG/rig.blend --python-exit-code 1 --python ${DH:-$R/scripts/rp63.py} -- $RG $O $TS mode=fk t17=1 tag=$RG clock=sim itms=$IT ovms=0 wbms=2.0 $MA "$@" > $R/logs/$TG.log 2>&1
echo "exit $? $TG"; rm -rf $R/tmp/$TG
