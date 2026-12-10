#!/bin/bash
# run_dh.sh <tag> <rig file> <kit dir> <plain|rigify> [k=v ...] : the deterministic window-pattern harness (simulated clock) on a kit folder
V=$PUPPET_WORK/window/v5_9/tests; TG=$1; RF=$2; CD=$3; K=$4; shift 4
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/out/dh; cp "$RF" $V/tmp/$TG/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=$CD
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $V/tmp/$TG/rig.blend --python-exit-code 1 --python $V/scripts/v6/dh.py -- $K $V/out/dh tasks tag=$TG "$@" > $V/logs/dh_$TG.log 2>&1
echo "exit $? $TG"; rm -rf $V/tmp/$TG
