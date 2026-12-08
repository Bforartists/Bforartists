#!/bin/bash
# usage: run.sh <blend> <script.py> [args...]   (env: RES=<userres folder>, BEXTRA="-t 1")
HERE="<work>/engines/mixamo"
[ "$ADDON" = "1" ] && RES="$HERE/addon/res"
export BLENDER_USER_RESOURCES="${RES:-$HERE/userres}"
export TEMP="$HERE/tmp" TMP="$HERE/tmp"
BLENDER="<bforartists>/bin/bforartists.exe"
f="$1"; s="$2"; shift 2
"$BLENDER" -b $BEXTRA --factory-startup "$f" --python-exit-code 1 --python "$s" -- "$@"
