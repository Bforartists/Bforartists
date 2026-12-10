#!/bin/bash
# usage: chk.sh <v3|v4_1> <T|LIKO|LIKOR>   runs the kit's check on one map
W=$PUPPET_WORK/kit/v4_1_engines/cloudrig
export WORK=$W PYTHONDONTWRITEBYTECODE=1
if [ "$1" = v3 ]; then C=$PUPPET_WORK/puppet-round/v3_kit/code; else C=$PUPPET_WORK/kit/v4_1/code; fi
N=check_$1_$2; mkdir -p $W/results/$N $W/tmp/$N
TAG=$N $C/run_bfa.sh $W/rig/rig_copy.blend $C/run_headless.py check $W/maps/cloudrig__biped_light__$2.json $W/results/$N $W/tmp/$N > $W/logs/$N.log 2>&1
echo "exit $? $N"
