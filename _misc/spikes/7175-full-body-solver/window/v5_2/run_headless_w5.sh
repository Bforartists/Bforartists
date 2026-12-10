#!/bin/bash
# usage: run_headless_w5.sh <plain|rigify>   headless tests of the window edition (own user resources, no window)
W=$PUPPET_WORK/window/v5_2; K=$1
if [ $K = plain ]; then RIG=$PUPPET_WORK/plain-chains/blends/A.blend; else RIG=$PUPPET_RIGS/rigify__biped_light.blend; fi
mkdir -p $W/tmp/h_$K $W/results
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/h_$K TEMP=$W/tmp/h_$K TMP=$W/tmp/h_$K
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $RIG --python-exit-code 1 --python $W/code/tests_headless.py -- $K $W/results > $W/logs/headless_$K.log 2>&1
echo "exit $?"
