#!/bin/bash
# usage: run.sh <tag> <script> [args]  (headless, factory startup, fresh user resources on D:, no autoexec)
W=$PUPPET_WORK/pins
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$W/userres_$1
export TEMP=$W/tmp TMP=$W/tmp
T=$1; S=$2; shift 2
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$PUPPET_WORK/plain-chains/blends/A.blend" --python-exit-code 1 --python "$S" -- "$@"
