#!/bin/bash
# usage: run.sh <blend or -> <script> [args...]   (headless, factory startup, fresh user resources on D:)
W=$PUPPET_WORK/plain-chains
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$W/userres_${TAG:-a}
export TEMP=$W/tmp TMP=$W/tmp
B=$1; S=$2; shift 2
if [ "$B" = "-" ]; then
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 --python-exit-code 1 --python "$S" -- "$@"
else
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
