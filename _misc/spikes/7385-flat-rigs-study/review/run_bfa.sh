#!/bin/bash
# usage: [EXEP=plain] run_bfa.sh <blend|-> <script> [args...]   headless only; private settings and temp folder in the review folder
R="$RIG_WORK\\flat_rigs_study\\review"
export BLENDER_USER_RESOURCES="$R\\userres" TEMP="$R\\tmp" TMP="$R\\tmp" PYTHONDONTWRITEBYTECODE=1
B="$1"; S="$2"; shift 2
EXE="$BFORARTISTS"
[ "$EXEP" = plain ] && EXE="$BLENDER"
if [ "$B" = "-" ]; then "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"; fi
