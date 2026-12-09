#!/bin/bash
# usage: run.sh <blend> <script.py> [args...]   (env BEXTRA e.g. "-t 1")
HERE="<work>/own_recipe/review"
export BLENDER_USER_RESOURCES="$HERE/userres"
export TEMP="$HERE/tmp" TMP="$HERE/tmp"
BLENDER="<bforartists>/bin/bforartists.exe"
f="$1"; s="$2"; shift 2
"$BLENDER" -b $BEXTRA --factory-startup "$f" --python-exit-code 1 --python "$s" -- "$@"
