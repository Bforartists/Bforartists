#!/bin/bash
# usage: run.sh <blend> <script.py> [args...]   (BEXTRA="-t 1" for single thread)
HERE="<work>/engines/arp"
export BLENDER_USER_RESOURCES="${URES:-$HERE/userres}"
export TEMP="$HERE/tmp" TMP="$HERE/tmp"
BLENDER="<bforartists>/bin/bforartists.exe"
f="$1"; s="$2"; shift 2
"$BLENDER" -b $BEXTRA --factory-startup "$f" --python-exit-code 1 --python "$s" -- "$@"
