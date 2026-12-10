#!/bin/bash
# usage: run_one.sh <tag> <code dir: v3|v4_1> <script> [args...]   one headless Bforartists on the copy of the rig. Script path relative to scripts/.
B=$PUPPET_WORK/puppet-round
W=$B/v4_1_engines/rigcreator
TAG=$1; V=$2; S=$3; shift 3
export PYTHONDONTWRITEBYTECODE=1
export PUPPET_CODE=$B/$V/code
export PYTHONPATH=$W/scripts
export RC_W=$W RC_TAG=$TAG RC_MAP=${RC_MAP:-$W/maps/rigcreator__biped_light__spine1.json}
export BLENDER_USER_RESOURCES=$W/userres_$TAG
export TEMP=$W/tmp TMP=$W/tmp
mkdir -p "$BLENDER_USER_RESOURCES" $W/results/$TAG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$W/rig/rigcreator__biped_light.blend" --python-exit-code 1 --python "$W/scripts/$S" -- "$@" > "$W/logs/$TAG.log" 2>&1
echo "exit $? $TAG"
