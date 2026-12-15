#!/bin/bash
# usage: run_bfa.sh [-f file.blend] script.py [args]  Bforartists headless, private user/tmp folders inside the work folder
HERE="$RIG_WORK/wp_l_quickrig/7301_quick_rig"
export BLENDER_USER_RESOURCES="$HERE/run/user"
export TEMP="$HERE/tmp"; export TMP="$HERE/tmp"
export PYTHONDONTWRITEBYTECODE=1
BLEND=""
if [ "$1" == "-f" ]; then BLEND="$2"; shift 2; fi
S="$1"; shift
"$BFORARTISTS" -b -Y --factory-startup $BLEND --python-exit-code 1 --python "$HERE/$S" -- "$@"
