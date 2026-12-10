#!/bin/bash
# usage: run_bfa.sh <bfa|blender> <blendfile or -> <script> [args after --]
W="$RIG_WORK/7179_arm_noscript"
WIN="$RIG_WORK\\7179_arm_noscript"
prog=$1; file=$2; script=$3; shift 3
if [ "$prog" = bfa ]; then
  EXE="$BFORARTISTS"
  export BLENDER_USER_RESOURCES="$WIN\\userres_bfa"
else
  EXE="$BLENDER"
  export BLENDER_USER_RESOURCES="$WIN\\userres_blender"
fi
export TEMP="$WIN\\tmp" TMP="$WIN\\tmp" PYTHONDONTWRITEBYTECODE=1
if [ "$file" = "-" ]; then
  "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$script" -- "$@"
else
  "$EXE" -b -Y --factory-startup "$file" --python-exit-code 1 --python "$script" -- "$@"
fi
