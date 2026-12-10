#!/bin/bash
# Review runner. usage: TAG=x run.sh <blend or -> <script> [args...]
# Headless, factory startup, fresh user resources inside review/, no autoexec, no window, temp on D:.
RV=$PUPPET_WORK/plain-chains/review
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$RV/userres_${TAG:-a}
mkdir -p "$BLENDER_USER_RESOURCES" "$RV/tmp"
export TEMP=$RV/tmp TMP=$RV/tmp
B=$1; S=$2; shift 2
EXE="$BFORARTISTS/bin/bforartists.exe"
if [ "$B" = "-" ]; then
  "$EXE" -b --factory-startup -t 1 --python-exit-code 1 --python "$S" -- "$@"
else
  "$EXE" -b --factory-startup -t 1 "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
