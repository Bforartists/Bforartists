#!/bin/bash
# usage: runp.sh <script.py> <v3|v4_1> <T|LIKO|LIKOR> <tag> [extra args after the out file]    one headless run, own user resources and temp
# result: results/<tag>/<script>_<ver>_<map>.json, log: logs/<tag>.log. FITMODE etc. pass through the environment.
W=$PUPPET_WORK/kit/v4_1_engines/cloudrig
S=$1; V=$2; M=$3; TG=$4; shift 4
if [ "$V" = v3 ]; then C=$PUPPET_WORK/puppet-round/v3_kit/code; else C=$PUPPET_WORK/kit/v4_1/code; fi
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/userres_$TG TEMP=$W/tmp TMP=$W/tmp
mkdir -p $W/results/$TG $W/results/tmp $W/tmp/userres_$TG
OUT=$W/results/$TG/${S%.py}_${V}_$M.json
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $W/rig/rig_copy.blend --python-exit-code 1 --python $W/scripts/$S -- $C $W/maps/cloudrig__biped_light__$M.json $OUT "$@" > $W/logs/$TG.log 2>&1
echo "exit $? $TG"
