#!/bin/bash
# run.sh <addon folder> <blend|-> <script> [args]  headless, everything written inside this folder
H="$(cd "$(dirname "$0")/.." && pwd -W)"
export BLENDER_USER_RESOURCES="$H/userres" TEMP="$H/tmp" TMP="$H/tmp" PYTHONDONTWRITEBYTECODE=1 RV_ADDON="$1" RC_OUT="$H/out"
B="$2"; S="$3"; shift 3
EXE="${EXE:-$BFORARTISTS}"
if [ "$B" = "-" ]; then "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"; fi
