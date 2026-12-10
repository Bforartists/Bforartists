#!/bin/bash
# usage: run_h.sh <v3|v4> <tag> <test> [options]  runs <v>/code/run_headless.py (v2 steps: check fit roundtrip hold ...) on the Rigify light biped with the v3 map. results/<v>_<tag>/, logs/<v>_<tag>.log
V4=$PUPPET_WORK/kit/v4_1
export WORK=$V4 PYTHONDONTWRITEBYTECODE=1
C=$PUPPET_WORK/puppet-round/$1/code
RIG=${RIG:-$PUPPET_RIGS/rigify__biped_light.blend}
MAP=${MAP:-$V4/code/maps/rigify__biped_light.json}
N=${PREFIX:-$1}_$2; T=$3; shift 3
mkdir -p $V4/results/$N $V4/tmp/$N
TAG=$N $C/run_bfa.sh $RIG $C/run_headless.py $T $MAP $V4/results/$N $V4/tmp/$N "$@" > $V4/logs/$N.log 2>&1
echo "exit $? $N"
