#!/bin/bash
# usage: run.sh <bfa|blender> <blendfile or -> <script> [args after --]
# Headless only, scripts auto-run off, private settings and temp folders inside the review folder.
R="$RIG_WORK\\7179_arm_noscript\\review"
prog=$1; file=$2; script=$3; shift 3
if [ "$prog" = bfa ]; then
  EXE="$BFORARTISTS"
  export BLENDER_USER_RESOURCES="$R\\userres_bfa"
else
  EXE="$BLENDER"
  export BLENDER_USER_RESOURCES="$R\\userres_blender"
fi
export TEMP="$R\\tmp" TMP="$R\\tmp" PYTHONDONTWRITEBYTECODE=1
if [ "$file" = "-" ]; then
  "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$script" -- "$@"
else
  "$EXE" -b -Y --factory-startup "$file" --python-exit-code 1 --python "$script" -- "$@"
fi
