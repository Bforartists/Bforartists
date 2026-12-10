#!/bin/bash
# usage: run_cloud.sh <v3|v4_1|v5> <map T|LIKOR> <test> <tag> [k=v ...]   one headless run of scripts/rv_cloud.py (the CloudRig review harness, copied) on the copy of the CloudRig light biped
W=$PUPPET_WORK/kit/v5
V=$1; M=$2; T=$3; TG=$4; shift 4
if [ "$V" = "v5" ]; then C=${V5CODE:-$W/code}; else C=$PUPPET_WORK/puppet-round/$V/code; fi
mkdir -p $W/tmp/ur_$V$M$TG $W/results/cloudrig $W/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/ur_$V$M$TG TEMP=$W/tmp/ur_$V$M$TG TMP=$W/tmp/ur_$V$M$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $W/rigs/cloudrig_light.blend --python-exit-code 1 --python $W/scripts/rv_cloud.py -- $C $W/maps/cloud_$M.json $T $W/results/cloudrig/${T}_${V}_$M$TG.json "$@" > $W/logs/cloud_${T}_${V}_$M$TG.log 2>&1
echo "exit $? $V $M $T"
