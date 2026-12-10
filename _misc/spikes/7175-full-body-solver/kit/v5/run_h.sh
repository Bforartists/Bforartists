#!/bin/bash
# usage: run_h.sh <v3|v4_1|v5> <tag> <headless test> [options]   runs v5/code/run_headless.py (the v2 steps: check, fit, hold, roundtrip ...) with the puppet of the given version
W=$PUPPET_WORK/kit/v5
export WORK=$W PYTHONDONTWRITEBYTECODE=1
if [ "$1" = "v5" ]; then export PUPPET_CODE=${V5CODE:-$W/code}; else export PUPPET_CODE=$PUPPET_WORK/puppet-round/$1/code; fi
RIG=${RIG:-$PUPPET_RIGS/rigify__biped_light.blend}
MAP=${MAP:-$W/code/maps/rigify__biped_light.json}
N=${PREFIX:-$1}_$2; T=$3; shift 3
mkdir -p $W/results/$N $W/tmp/$N
TAG=$N $W/code/run_bfa.sh $RIG ${CODE_TESTS:-$W/code}/run_headless.py $T $MAP $W/results/$N $W/tmp/$N "$@" > $W/logs/$N.log 2>&1
echo "exit $? $N"
