#!/bin/bash
# RV66 reviewer: hl.sh <code dir> <plain|rigify> <tag>   headless tests_headless.py of the given code dir, results into review/out/hl/<tag>
# env passed through as set by the caller (PUPPET_TUNING / PUPPET_PRIORITY / PUPPET_SOFT_LIMITS / PUPPET_L1_FAST); every other PUPPET_* is whatever the caller has
R=$PUPPET_WORK/window/v6_6/review; CODE=$1; K=$2; TAG=$3
if [ $K = plain ]; then RIG=$R/kit/tests/rigs/plain_A.blend; else RIG=$R/kit/tests/rigs/rigify__biped_light.blend; fi
U=$R/kit/tests/tmp/h_$TAG; rm -rf $U; mkdir -p $U $R/out/hl/$TAG
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $RIG --python-exit-code 1 --python $CODE/tests_headless.py -- $K $R/out/hl/$TAG > $R/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG) env T=$PUPPET_TUNING P=$PUPPET_PRIORITY S=$PUPPET_SOFT_LIMITS F=$PUPPET_L1_FAST"
