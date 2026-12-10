#!/bin/bash
# hl.sh <plain|rigify> <tag> [map file name]: tests_headless.py of the v5.6 code on a copy of the test rig, results into review/out/hl_<tag>
W=$PUPPET_WORK/window/v5_6; K=$1; TAG=$2
if [ $K = plain ]; then RIG=$W/tests/rigs/plain_A.blend; else RIG=$W/tests/rigs/rigify__biped_light.blend; fi
[ -n "$3" ] && export PUPPET_RIG_MAP=$3
U=$W/review/tmp/hl_$TAG; rm -rf $U; mkdir -p $U/ures $W/review/out/hl_$TAG; cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $W/code/tests_headless.py -- $K $W/review/out/hl_$TAG > $W/review/logs/hl_$TAG.log 2>&1
rc=$?; rm -rf $U; echo "exit $rc ($TAG)"
