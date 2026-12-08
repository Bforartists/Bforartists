#!/bin/bash
# usage: run.sh <tag> <blend> <script> [args...]   one headless Bforartists, own user resources and temp inside the review folder
RV=<work>/engines/cloudrig/review
TAG=$1; B=$2; S=$3; shift 3
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$RV/tmp/userres_$TAG
export TEMP=$RV/tmp TMP=$RV/tmp
mkdir -p $BLENDER_USER_RESOURCES
"<bforartists>/bin/bforartists.exe" -b --factory-startup -t 1 "$B" --python-exit-code 1 --python "$S" -- "$@" > $RV/logs/$TAG.log 2>&1
echo "exit $? $TAG"
