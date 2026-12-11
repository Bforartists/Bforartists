#!/bin/bash
# Review runner, headless only: run_head.sh <blend|-> <script> [args...]. Private settings and temp inside the review folder, no GPU.
R="$RIG_WORK/7178_drop_part_v3/review"
export BLENDER_USER_RESOURCES="$RIG_WORK\\7178_drop_part_v3\\review\\userres\\head"
export TEMP="$RIG_WORK\\7178_drop_part_v3\\review\\tmp" TMP="$RIG_WORK\\7178_drop_part_v3\\review\\tmp" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$R/userres/head" "$R/tmp"
B="$1"; S="$2"; shift 2
EXE="${REVIEW_EXE:-$BFORARTISTS}"
if [ "$B" = "-" ]; then
 "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else
 "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
