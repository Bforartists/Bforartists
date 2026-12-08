#!/bin/bash
# usage: run_on.sh <tag> <script.py> [args...]   same as run.sh, with the Rig Creator add-on enabled from the earlier review's private extension folder (read only, not copied)
RV=<work>/engines/rigcreator/review
TAG=$1; S=$2; shift 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$RV/scripts
export BLENDER_USER_RESOURCES=$RV/tmp/userres_$TAG
export BLENDER_USER_EXTENSIONS="<work>/engines/rigcreator/userres_on/extensions"
export TEMP=$RV/tmp TMP=$RV/tmp
mkdir -p "$BLENDER_USER_RESOURCES"
echo "ADDON=on CODE=${RV_CODE:-frozen} MAP=${RV_MAP:-tester}" > "$RV/out/$TAG.env"
"<bforartists>/bin/bforartists.exe" -b --factory-startup -t 1 --addons bl_ext.user_default.rig_creator "$RV/rig/rigcreator__biped_light.blend" --python-exit-code 1 --python "$RV/scripts/$S" -- "$@" > "$RV/out/$TAG.log" 2>&1
echo "exit $? $TAG"
