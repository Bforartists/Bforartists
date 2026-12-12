#!/bin/bash
# RK1: run_hl_scratch.sh <window copy> <plain|rigify> <tag>  = v6_5_window\run_hl.sh on a COPY of the window (results into <copy>/tests/out/<tag>); the environment passes through (PUPPET_TUNING / PUPPET_PRIORITY)
W=$1; K=$2; TAG=$3
if [ $K = plain ]; then RIG=$W/tests/rigs/plain_A.blend; else RIG=$W/tests/rigs/rigify__biped_light.blend; fi
U=$W/tests/tmp/h_$TAG; rm -rf $U; mkdir -p $U $W/tests/out/$TAG
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $RIG --python-exit-code 1 --python $W/code/tests_headless.py -- $K $W/tests/out/$TAG > $W/tests/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG)"
