#!/bin/bash
# usage: run_file.sh <tag> <on|off> <blend> <script.py> [args...]   like run.sh / run_on.sh but on any blend file (review copies only)
RV=<work>/engines/rigcreator/review
TAG=$1; MODE=$2; B=$3; S=$4; shift 4
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/userres_$TAG TEMP=$RV/tmp TMP=$RV/tmp
mkdir -p "$BLENDER_USER_RESOURCES"
ADD=""
if [ "$MODE" = "on" ]; then export BLENDER_USER_EXTENSIONS="<work>/engines/rigcreator/userres_on/extensions"; ADD="--addons bl_ext.user_default.rig_creator"; fi
echo "ADDON=$MODE FILE=$B" > "$RV/out/$TAG.env"
"<bforartists>/bin/bforartists.exe" -b --factory-startup -t 1 $ADD "$B" --python-exit-code 1 --python "$RV/scripts/$S" -- "$@" > "$RV/out/$TAG.log" 2>&1
echo "exit $? $TAG"
