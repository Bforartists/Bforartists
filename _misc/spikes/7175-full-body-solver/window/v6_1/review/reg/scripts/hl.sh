#!/bin/bash
# hl.sh <v61|patch> <plain|rigify>
REG=$PUPPET_WORK/window/v6_1/review/reg; W=$PUPPET_WORK/window/v6_1
CODE=$1; K=$2; TAG=hl_${CODE}_$K
if [ $CODE = v61 ]; then CD=$W/code; else CD=$W/review/code_patch; fi
if [ $K = plain ]; then RIG=$W/tests/rigs/plain_A.blend; else RIG=$W/tests/rigs/rigify__biped_light.blend; fi
U=$REG/tmp/$TAG; rm -rf $U $REG/out/$TAG; mkdir -p $U $REG/out/$TAG
cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $CD/tests_headless.py -- $K $REG/out/$TAG > $REG/logs/$TAG.log 2>&1
echo "exit $? $TAG"
rm -rf $U
