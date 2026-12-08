#!/bin/bash
# usage: TAG=x run.sh <script.py> [args...]   (headless, factory startup, own user resources, no autoexec, on the review's copy of the rig)
REV=<work>/engines/arp/review
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$REV/tmp/userres_${TAG:-a}
export TEMP=$REV/tmp TMP=$REV/tmp
S=$1; shift
"<bforartists>/bin/bforartists.exe" -b --factory-startup -t 1 "$REV/blend/arp__biped_light.blend" --python-exit-code 1 --python "$REV/scripts/$S" -- "$@" > "$REV/logs/${TAG:-a}.log" 2>&1
echo "exit $? ${TAG:-a}"
