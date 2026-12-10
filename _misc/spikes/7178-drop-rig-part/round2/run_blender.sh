#!/bin/bash
# plain Blender, headless: run_blender.sh <blend|-> <script> [args...]
export BLENDER_USER_RESOURCES="$RIG_WORK\\7178_drop_part_v2\\userres_blender" TEMP="$RIG_WORK\\7178_drop_part_v2\\tmp" TMP="$RIG_WORK\\7178_drop_part_v2\\tmp" PYTHONDONTWRITEBYTECODE=1
B="$1"; S="$2"; shift 2
EXE="$BLENDER"
if [ "$B" = "-" ]; then "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"; fi
