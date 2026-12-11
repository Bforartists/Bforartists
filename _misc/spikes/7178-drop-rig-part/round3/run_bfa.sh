#!/bin/bash
# usage: run_bfa.sh <blend|-> <script> [args...]   (headless only, private settings and temp folders, never a GPU)
W="$RIG_WORK/7178_drop_part_v3"
export BLENDER_USER_RESOURCES="$RIG_WORK\\7178_drop_part_v3\\userres_head" TEMP="$RIG_WORK\\7178_drop_part_v3\\tmp" TMP="$RIG_WORK\\7178_drop_part_v3\\tmp" PYTHONDONTWRITEBYTECODE=1
B="$1"; S="$2"; shift 2
EXE="$BFORARTISTS"
if [ "$B" = "-" ]; then
 "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else
 "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
