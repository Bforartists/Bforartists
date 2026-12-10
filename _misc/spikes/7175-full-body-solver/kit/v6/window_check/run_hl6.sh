#!/bin/bash
# run_hl6.sh <plain|rigify> <tag> [code dir]: the window edition's headless tests (v5_6_window tests_headless.py, unchanged copy) against kit v6, on a COPY of the test rig; results in v6/window_check/out/<tag>
V=$PUPPET_WORK/kit/v6; K=$1; TAG=$2; CD=${3:-$V/window_check/code}
if [ $K = plain ]; then RIG=$PUPPET_WORK/window/v5_6/tests/rigs/plain_A.blend; else RIG=$PUPPET_WORK/window/v5_6/tests/rigs/rigify__biped_light.blend; fi
export PUPPET_RIG_MAP=rigify__biped_light__readorg.json
U=$V/tmp/hl_$TAG; rm -rf $U; mkdir -p $U $V/window_check/out/$TAG $V/results/logs; cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U
mkdir -p $U/ures
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $CD/tests_headless.py -- $K $V/window_check/out/$TAG > $V/results/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG)"; rm -rf $U
