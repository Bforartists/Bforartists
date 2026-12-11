#!/bin/bash
# hl.sh <delivered|patch> <plain|rigify>
W=$PUPPET_WORK/window/v6_2; REG=$W/review/reg; C=$1; K=$2
if [ $C = delivered ]; then CODE=$W/code; else CODE=$W/review/code_patch_full; fi
RIG=$REG/tmp/plain_A.blend; [ $K = rigify ] && RIG=$REG/tmp/rigify__biped_light.blend
TAG=hl_${C}_$K$3; U=$REG/tmp/$TAG; rm -rf $U $REG/out/$TAG; mkdir -p $U $REG/out/$TAG
cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U PUPPET_CODE=$CODE
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $REG/scripts/hl_wrap.py -- $CODE $K $REG/out/$TAG > $REG/logs/$TAG.log 2>&1
echo "exit $? $TAG"
