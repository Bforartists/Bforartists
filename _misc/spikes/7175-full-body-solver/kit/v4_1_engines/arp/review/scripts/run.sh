#!/bin/bash
# usage: run.sh <v3|v41> <tag> <script.py> [args...]   -> logs/<tag>.log, results written by the script into out/
# Headless only, factory startup, own user resources and temp inside the review folder, no autoexec.
RV=$PUPPET_WORK/kit/v4_1_engines/arp/review
VER=$1; TAG=$2; SCR=$3; shift 3
if [ "$VER" = v3 ]; then export PUPPET_CODE=$PUPPET_WORK/puppet-round/v3_kit/code; else export PUPPET_CODE=$PUPPET_WORK/kit/v4_1/code; fi
export PUPPET_VER=$VER PYTHONDONTWRITEBYTECODE=1
export PUPPET_MAP=${PUPPET_MAP:-$( [ "$VER" = v3 ] && echo $PUPPET_WORK/kit/v4_1_engines/arp/maps/arp__best_asbone.json || echo $PUPPET_WORK/kit/v4_1_engines/arp/maps/arp__best_read.json )}
mkdir -p $RV/userres/$TAG $RV/tmp/$TAG $RV/logs $RV/out
BLENDER_USER_RESOURCES=$RV/userres/$TAG TEMP=$RV/tmp/$TAG TMP=$RV/tmp/$TAG \
 "$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/blend/rig_copy.blend" \
 --python-exit-code 1 --python "$RV/scripts/$SCR" -- "$TAG" "$@" > "$RV/logs/$TAG.log" 2>&1
echo "exit $? $TAG"
