#!/bin/bash
# run_hl.sh <plain|rigify> <tag> [map file name in code/maps]  headless tests_headless.py, results into tests/out/<tag>
W=$PUPPET_WORK/window/v6_3; K=$1; TAG=$2
if [ $K = plain ]; then RIG=$W/tests/rigs/plain_A.blend; else RIG=$W/tests/rigs/rigify__biped_light.blend; fi
[ -n "$3" ] && export PUPPET_RIG_MAP=$3
U=$W/tests/tmp/h_$TAG; rm -rf $U; mkdir -p $U $W/tests/out/$TAG
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $RIG --python-exit-code 1 --python $W/code/tests_headless.py -- $K $W/tests/out/$TAG > $W/tests/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG)"
