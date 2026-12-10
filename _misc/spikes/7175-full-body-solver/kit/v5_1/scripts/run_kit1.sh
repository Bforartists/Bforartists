#!/bin/bash
# usage: [PUPPET_PRESET=puppet] run_kit1.sh <prefix> <tag> <T|H> <test> [options]   one step of the kit (rig_tests.py = T, run_headless.py = H) on the Rigify light biped with the code in $KCODE (default v5_1/code); results in results/<prefix>_<tag>/   V51
W=$PUPPET_WORK/kit/v5_1
export WORK=$W PYTHONDONTWRITEBYTECODE=1 PUPPET_CODE=${KCODE:-$W/code}
RIG=$W/rigs/rigify__biped_light.blend; MAP=$PUPPET_CODE/maps/rigify__biped_light.json
P=$1; TG=$2; KIND=$3; T=$4; shift 4
N=${P}_$TG; mkdir -p $W/results/$N $W/tmp/$N
if [ $KIND = T ]; then SC=$W/code/rig_tests.py; else SC=$W/code/run_headless.py; fi
TAG=$N $W/code/run_bfa.sh $RIG $SC $T $MAP $W/results/$N $W/tmp/$N "$@" > $W/logs/kit_$N.log 2>&1
echo "exit $? $N"
