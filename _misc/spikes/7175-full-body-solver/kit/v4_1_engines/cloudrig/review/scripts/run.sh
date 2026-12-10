#!/bin/bash
# usage: run.sh <script.py> <tag> [args...]   one headless run on the review's copy of the rig; own user resources and temp
R=$PUPPET_WORK/kit/v4_1_engines/cloudrig/review
S=$1; TG=$2; shift 2
mkdir -p $R/tmp/ur_$TG $R/tmp/t_$TG $R/out $R/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$R/tmp/ur_$TG TEMP=$R/tmp/t_$TG TMP=$R/tmp/t_$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $R/tmp/rig_copy.blend --python-exit-code 1 --python $R/scripts/$S -- "$@" > $R/logs/$TG.log 2>&1
echo "exit $? $TG"
