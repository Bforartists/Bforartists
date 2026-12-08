#!/bin/bash
# usage: run.sh <blend> <script.py> [args...]    (add-on OFF: private empty user resources)
HERE="<work>/engines/rigcreator"
export BLENDER_USER_RESOURCES="${RES:-$HERE/userres}"
export TEMP="$HERE/tmp" TMP="$HERE/tmp"
BLENDER="<bforartists>/bin/bforartists.exe"
f="$1"; s="$2"; shift 2
"$BLENDER" -b -t 1 --factory-startup "$f" --python-exit-code 1 --python "$s" -- "$@"
