#!/bin/bash
# dh63.sh <label> <kit code dir> <plain|rigify> <tests> [k=v ...] : deterministic window-pattern harness (dh.py, simulated clock) on plain_A / rigify biped, results in tests/p63/out/<label>/
W=$PUPPET_WORK/window/v6_3; P=$W/tests/p63
LB=$1; KIT=$2; RG=$3; TS=$4; shift 4
O=$P/out/$LB; mkdir -p $O $P/logs
if [ $RG == plain ]; then BL=$W/tests/rigs/plain_A.blend; MA=""; MD=fk; IT=1.7; else BL=$W/tests/rigs/rigify__biped_light.blend; MA="map=$W/code/maps/rigify__biped_light__readorg.json"; MD=fk; IT=1.15; fi
TG=${LB}_$RG; rm -rf $P/tmp/$TG; mkdir -p $P/tmp/$TG/ures; cp $BL $P/tmp/$TG/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$P/tmp/$TG/ures TEMP=$P/tmp/$TG TMP=$P/tmp/$TG PUPPET_CODE=$KIT
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $P/tmp/$TG/rig.blend --python-exit-code 1 --python ${DH:-$W/tests/scripts/v6/dh.py} -- $RG $O $TS mode=$MD t17=1 tag=$RG clock=sim itms=$IT ovms=0 wbms=2.0 $MA "$@" > $P/logs/$TG.log 2>&1
echo "exit $? $TG"; rm -rf $P/tmp/$TG
