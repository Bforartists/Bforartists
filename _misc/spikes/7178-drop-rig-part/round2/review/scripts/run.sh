#!/bin/bash
# review runner, headless only: run.sh bfa|blender <blend|-> <script> [args...]
# private settings and temp folders inside review/; never a window, never the GPU.
RV="$RIG_WORK/7178_drop_part_v2/review"
WHICH="$1"; B="$2"; S="$3"; shift 3
if [ "$WHICH" = "blender" ]; then
  EXE="$BLENDER"; UR="userres_blender"
else
  EXE="$BFORARTISTS"; UR="userres"
fi
export BLENDER_USER_RESOURCES="$RIG_WORK\\7178_drop_part_v2\\review\\$UR"
export TEMP="$RIG_WORK\\7178_drop_part_v2\\review\\tmp" TMP="$RIG_WORK\\7178_drop_part_v2\\review\\tmp" PYTHONDONTWRITEBYTECODE=1
if [ "$B" = "-" ]; then "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"; fi
