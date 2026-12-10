#!/bin/bash
B=$PUPPET_WORK/puppet-round; W=$B/v6/review/window_v57; K=$1; C=$2; TAG=surf_${K}_$C
if [ $K = plain ]; then RIG=$B/v5_7_window/tests/rigs/plain_A.blend; else RIG=$B/v5_7_window/tests/rigs/rigify__biped_light.blend; fi
U=$W/tmp/s_$TAG; rm -rf $U; mkdir -p $U/ures; cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U WCODE=$W/$C
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $W/surf_test.py -- $K $W/out/$TAG.json > $W/logs/$TAG.log 2>&1
echo "exit $? ($TAG)"
