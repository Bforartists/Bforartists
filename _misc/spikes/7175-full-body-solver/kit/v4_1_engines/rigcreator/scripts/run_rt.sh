#!/bin/bash
# usage: run_rt.sh <tag> <v3|v4_1> <script: kit|patched> <test> <map short name> [options...]
# runs rig_tests.py (the kit's, or my one-patch copy in scripts/patched) with the puppet code of v3 or v4.1 on the copy of the rig. results/<tag>, logs/<tag>.log
B=$PUPPET_WORK/puppet-round; W=$B/v4_1_engines/rigcreator
TAG=$1; V=$2; WHICH=$3; T=$4; MP=$5; shift 5
export WORK=$W PYTHONDONTWRITEBYTECODE=1 PUPPET_CODE=$B/$V/code
if [ "$WHICH" = patched ]; then SCR=$W/scripts/patched/rig_tests.py; else SCR=$B/v4_1/code/rig_tests.py; fi
mkdir -p $W/results/$TAG $W/tmp/$TAG
TAG=$TAG $B/v4_1/code/run_bfa.sh $W/rig/rigcreator__biped_light.blend $SCR $T $W/maps/rigcreator__biped_light__$MP.json $W/results/$TAG $W/tmp/$TAG "$@" > $W/logs/$TAG.log 2>&1
echo "exit $? $TAG"
