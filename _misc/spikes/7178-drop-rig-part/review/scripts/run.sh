#!/bin/bash
# Review runner: headless Bforartists with private settings and temp folders inside the review folder.
# usage: run.sh <blend|-> <script> [args...]
RV="$RIG_WORK/7178_drop_part/review"
export BLENDER_USER_RESOURCES="$RV/userres" TEMP="$RV/tmp" TMP="$RV/tmp" PYTHONDONTWRITEBYTECODE=1
EXE="$BFORARTISTS"
B="$1"; S="$2"; shift 2
if [ "$B" = "-" ]; then
  "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else
  "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
