#!/bin/bash
# usage: run_ref4.sh <v3|v4> <tag> <script.py> [args]  (env PUPPET_FLIP_BASE etc. pass through). Reference scripts copied from v3/ref_scripts; results in results/<tag>/, log logs/<tag>.log
V=$PUPPET_WORK/kit/v4_1
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/userres_$2 TEMP=$V/tmp TMP=$V/tmp
export REVIEW_CODE_DIR=$PUPPET_WORK/puppet-round/$1/code REF_OUT=$V/results/$2
mkdir -p "$BLENDER_USER_RESOURCES" "$REF_OUT"; S=$3; T=$2; shift 3
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 ${RIG:-$PUPPET_RIGS/rigify__biped_light.blend} --python-exit-code 1 --python "$V/ref_scripts/$S" -- "$@" > "$V/logs/$T.log" 2>&1
echo "exit $? $T"
