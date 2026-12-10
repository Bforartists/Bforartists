#!/bin/bash
# usage: run_t.sh <v3|v4> <tag> <test> [options]   runs v4/code/rig_tests.py with the puppet code of v3 or v4 (PUPPET_CODE). Results in results/<v>_<tag>/, log in logs/<v>_<tag>.log
V4=$PUPPET_WORK/kit/v4_1
export WORK=$V4 PYTHONDONTWRITEBYTECODE=1
export PUPPET_CODE=$PUPPET_WORK/puppet-round/$1/code
RIG=${RIG:-$PUPPET_RIGS/rigify__biped_light.blend}
MAP=${MAP:-$V4/code/maps/rigify__biped_light.json}
N=${PREFIX:-$1}_$2; T=$3; shift 3
mkdir -p $V4/results/$N $V4/tmp/$N
TAG=$N $V4/code/run_bfa.sh $RIG $V4/code/rig_tests.py $T $MAP $V4/results/$N $V4/tmp/$N "$@" > $V4/logs/$N.log 2>&1
echo "exit $? $N"
