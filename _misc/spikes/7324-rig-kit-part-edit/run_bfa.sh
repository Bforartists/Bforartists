#!/bin/bash
# usage: run_bfa.sh <blend|-> <script> [args...]   (headless only, private settings and temp folders, never a GPU)
W="$RIG_WORK/7324_part_edit"
export BLENDER_USER_RESOURCES="$RIG_WORK\\7324_part_edit\\userres_head" TEMP="$RIG_WORK\\7324_part_edit\\tmp" TMP="$RIG_WORK\\7324_part_edit\\tmp" PYTHONDONTWRITEBYTECODE=1
B="$1"; S="$2"; shift 2
EXE="$BFORARTISTS"
if [ "$B" = "-" ]; then
 "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else
 "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
