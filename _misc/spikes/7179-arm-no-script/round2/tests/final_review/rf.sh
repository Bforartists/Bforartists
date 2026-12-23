#!/bin/bash
# rf.sh bfa|bl <blend or -> <script> args   (headless, scripts in files off)
R=$(cd "$(dirname "$0")" && pwd -W); mkdir -p "$R/tmp" "$R/ur"; export TEMP="$R/tmp" TMP="$R/tmp" PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$R/ur"
export RF_HERE="$R"
E="$BFORARTISTS"; [ "$1" = bl ] && E="$BLENDER"
F="$2"; S="$3"; shift 3; [ "$F" = - ] && F=""
"$E" -b -Y --factory-startup ${F:+"$F"} --python-exit-code 1 --python "$R/$S" -- "$@" 2>&1
