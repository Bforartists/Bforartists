#!/bin/bash
# V61w: the v6.0 code (read only) run through the same headless script, results in v6_3_window\tests\out\v60_rerun_<kind> : run-to-run reference for the boolean that moved
K=$1; W0=$PUPPET_WORK/window/v6_3; W=$PUPPET_WORK/window/v6_3; TAG=v60_rerun_$K
if [ $K = plain ]; then RIG=$W/tests/rigs/plain_A.blend; else RIG=$W/tests/rigs/rigify__biped_light.blend; fi
U=$W/tests/tmp/h_$TAG; rm -rf $U; mkdir -p $U $W/tests/out/$TAG
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $RIG --python-exit-code 1 --python $W0/code/tests_headless.py -- $K $W/tests/out/$TAG > $W/tests/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG)"
