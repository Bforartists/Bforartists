#!/bin/bash
# rv_env.sh <bfa|blender> <blend|-> <script> [args]  headless, private folders inside the review folder
R='$RIG_WORK\7382_asset_entry\review_r1'
export BLENDER_USER_RESOURCES="$R\\userres_$1" TEMP="$R\\tmp" TMP="$R\\tmp" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$RIG_WORK/7382_asset_entry/review_r1/tmp"
EXE="$BFORARTISTS"
[ "$1" = blender ] && EXE="$BLENDER"
B="$2"; P="$3"; shift 3
if [ "$B" = "-" ]; then "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$P" -- "$@"; else "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$P" -- "$@"; fi
