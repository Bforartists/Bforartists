#!/bin/bash
# usage: run.sh <tag> <code: v41|v3|patch name> <map: spine1|tester|...> <script> [args...]
# One headless Bforartists on the review's copy of the rig. Own user resources and temp inside the review folder. No autoexec.
W=$PUPPET_WORK/kit/v4_1_engines/rigcreator/review
TAG=$1; V=$2; M=$3; S=$4; shift 4
export PYTHONDONTWRITEBYTECODE=1
case $V in v41|v3) CODE=$W/frozen/$V;; *) CODE=$W/patch/$V;; esac
export RV_CODE=$CODE RV_VER=$V RV_W=$W RV_TAG=$TAG RV_MAP=$W/rig/map_$M.json
export BLENDER_USER_RESOURCES=$W/tmp/ur_$TAG TEMP=$W/tmp TMP=$W/tmp
mkdir -p "$BLENDER_USER_RESOURCES" "$W/out/$TAG"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$W/rig/rigcreator__biped_light.blend" --python-exit-code 1 --python "$W/scripts/$S" -- "$@" > "$W/out/$TAG.log" 2>&1
echo "exit $? $TAG"
