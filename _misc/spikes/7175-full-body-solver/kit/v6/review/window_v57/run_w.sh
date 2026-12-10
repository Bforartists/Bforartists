#!/bin/bash
# run_w.sh <plain|rigify> <codedir name> : tests_headless.py on a COPY of the rig
B=$PUPPET_WORK/puppet-round; W=$B/v6/review/window_v57; K=$1; C=$2; TAG=${K}_$C
if [ $K = plain ]; then RIG=$B/v5_7_window/tests/rigs/plain_A.blend; else RIG=$B/v5_7_window/tests/rigs/rigify__biped_light.blend; export PUPPET_RIG_MAP=rigify__biped_light__readorg.json; fi
U=$W/tmp/h_$TAG; rm -rf $U; mkdir -p $U/ures $W/out/$TAG; cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $W/$C/tests_headless.py -- $K $W/out/$TAG > $W/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG)"
