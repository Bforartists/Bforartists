#!/bin/bash
# run_hl.sh <code dir> <plain|rigify> <tag>   headless tests_headless.py from <code dir> on a COPY of the rig; results in review/reg/out/<tag>
REG=$PUPPET_WORK/window/v6_0/review/reg; W=$PUPPET_WORK/window/v6_0
CODE=$1; K=$2; TAG=$3
if [ $K = plain ]; then SRC=$W/tests/rigs/plain_A.blend; else SRC=$W/tests/rigs/rigify__biped_light.blend; fi
U=$REG/tmp/h_$TAG; rm -rf $U; mkdir -p $U $REG/out/$TAG
cp $SRC $U/rig_copy.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig_copy.blend --python-exit-code 1 --python $CODE/tests_headless.py -- $K $REG/out/$TAG > $REG/out/$TAG.log 2>&1
echo "exit $? ($TAG)"
