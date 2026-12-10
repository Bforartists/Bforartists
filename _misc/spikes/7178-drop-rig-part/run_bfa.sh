#!/bin/bash
# usage: run_bfa.sh <blend|-> <script> [args...]
W="$RIG_WORK/7178_drop_part"
export BLENDER_USER_RESOURCES="$W/userres" TEMP="$W/tmp" TMP="$W/tmp" PYTHONDONTWRITEBYTECODE=1
B="$1"; S="$2"; shift 2
if [ "$B" = "-" ]; then
 "$BFORARTISTS" -b --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else
 "$BFORARTISTS" -b --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
