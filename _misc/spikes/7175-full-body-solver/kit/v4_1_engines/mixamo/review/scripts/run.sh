#!/bin/bash
# usage: run.sh <v3|v41> <tag> <script.py> [map: best|tester|wideall] [extra env as K=V ...] -- [script args]
# Headless only: -b --factory-startup -t 1, own user resources and temp inside the review folder, no autoexec.
W=$PUPPET_WORK/kit/v4_1_engines/mixamo/review
V=$1; TAG=$2; SCR=$3; MAPN=${4:-best}; shift 4
while [ $# -gt 0 ] && [ "$1" != "--" ]; do export "$1"; shift; done
[ "$1" = "--" ] && shift
case $MAPN in best) MAP=$W/rig/mixamo_best.json;; tester) MAP=$W/rig/mixamo_tester.json;; wideall) MAP=$W/rig/map_wideall.json;; esac
export PUPPET_CODE=$W/frozen/$V RV_MAP=$MAP RV_OUT=$W/out/$TAG RV_TMP=$W/tmp/$TAG RV_TAG=$TAG RV_VER=$V PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$W/tmp/userres_$TAG TEMP=$W/tmp/$TAG TMP=$W/tmp/$TAG
mkdir -p $RV_OUT $RV_TMP $BLENDER_USER_RESOURCES
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $W/rig/mixamo__biped_light.blend --python-exit-code 1 --python $W/scripts/$SCR -- "$@" > $W/out/$TAG.log 2>&1
echo "exit $? $TAG"
