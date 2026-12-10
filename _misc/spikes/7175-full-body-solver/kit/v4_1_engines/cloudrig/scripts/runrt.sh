#!/bin/bash
# usage: runrt.sh <rig_tests.py | rig_tests_cr.py> <v3|v4_1> <T|LIKO|LIKOR> <test> [options]
# runs the 4.1 rig_tests (frozen, or the patched copy) with the puppet of v3 or v4.1 (PUPPET_CODE). Results results/rt_<ver>_<map>_<test>/, log logs/rt_...log
W=$PUPPET_WORK/kit/v4_1_engines/cloudrig
SCR=$1; V=$2; M=$3; T=$4; shift 4
if [ "$V" = v3 ]; then export PUPPET_CODE=$PUPPET_WORK/puppet-round/v3_kit/code; else export PUPPET_CODE=$PUPPET_WORK/kit/v4_1/code; fi
if [ "$SCR" = rig_tests.py ]; then S=$PUPPET_WORK/kit/v4_1/code/rig_tests.py; else S=$W/scripts/$SCR; fi
N=rt_${V}_${M}_$T$([ "$SCR" = rig_tests_cr.py ] && echo _cr)
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/userres_$N TEMP=$W/tmp TMP=$W/tmp
mkdir -p $W/results/$N $W/tmp/$N $W/tmp/userres_$N
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $W/rig/rig_copy.blend --python-exit-code 1 --python $S -- $T $W/maps/cloudrig__biped_light__$M.json $W/results/$N $W/tmp/$N "$@" > $W/logs/$N.log 2>&1
echo "exit $? $N"
