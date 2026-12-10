#!/bin/bash
# usage: run_s2.sh <plain|rigify> <suite S|N|E> <tag> [options]   one headless run of scripts/s2_run.py; results in results/s2_<kind>/<tag>/
W=$PUPPET_WORK/kit/v5
K=$1; SU=$2; TG=$3; shift 3
if [ $K = plain ]; then RIG=$PUPPET_WORK/plain-chains/blends/A.blend; else RIG=$PUPPET_RIGS/rigify__biped_light.blend; fi
OUTD=$W/results/s2_$K/$TG; mkdir -p $OUTD $W/tmp/s2_${K}_$TG
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/s2_${K}_$TG TEMP=$W/tmp/s2_${K}_$TG TMP=$W/tmp/s2_${K}_$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $RIG --python-exit-code 1 --python $W/scripts/s2_run.py -- $K $OUTD $SU "$@" > $W/logs/s2_${K}_${SU}_$TG.log 2>&1
echo "exit $? $K $SU $TG"
