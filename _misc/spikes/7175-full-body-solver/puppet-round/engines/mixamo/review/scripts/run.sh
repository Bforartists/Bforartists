#!/bin/bash
# usage: run.sh <tag> <script.py> [args...]   one headless Bforartists on the review's copy of the rig
# own user resources and temp inside review/, never --enable-autoexec, factory startup, one thread
RV=<work>/engines/mixamo/review
TAG=$1; S=$2; shift 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$RV/scripts
export BLENDER_USER_RESOURCES=$RV/tmp/userres_$TAG
export TEMP=$RV/tmp TMP=$RV/tmp
mkdir -p "$BLENDER_USER_RESOURCES"
echo "CODE=${RV_CODE:-frozen} MAP=${RV_MAP:-tester} FIX_TR=$RV_FIX_TR FIX_LOC=$RV_FIX_LOC" > "$RV/out/$TAG.env"
"<bforartists>/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/rig/mixamo__biped_light.blend" --python-exit-code 1 --python "$RV/scripts/$S" -- "$@" > "$RV/out/$TAG.log" 2>&1
echo "exit $? $TAG"
