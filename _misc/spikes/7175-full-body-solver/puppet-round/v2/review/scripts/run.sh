#!/bin/bash
# usage: run.sh <tag> <script.py> [args...]   headless, factory startup, own user resources, no autoexec, rig copy in review/blend
RV=<work>/v2/review
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$RV/tmp/userres_$1
export TEMP=$RV/tmp TMP=$RV/tmp
mkdir -p "$BLENDER_USER_RESOURCES"
TAG=$1; S=$2; shift 2
"<bforartists>/bin/bforartists.exe" -b --factory-startup ${THREADS:--t 1} "$RV/blend/rig.blend" --python-exit-code 1 --python "$RV/scripts/$S" -- "$@" > "$RV/out/$TAG.log" 2>&1
echo "exit $? $TAG"
