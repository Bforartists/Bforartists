#!/bin/bash
# usage: URES=arp|plain run.sh <blend> <script.py> [args...]
HERE="<work>/engines/arp/review"
if [ "$URES" = "arp" ]; then export BLENDER_USER_RESOURCES="$HERE/userres_arp"; else export BLENDER_USER_RESOURCES="$HERE/userres_plain"; fi
export TEMP="$HERE/tmp" TMP="$HERE/tmp"
BLENDER="${BLENDER:-<bforartists>/bin/bforartists.exe}"
f="$1"; s="$2"; shift 2
"$BLENDER" -b -t 1 --factory-startup "$f" --python-exit-code 1 --python "$s" -- "$@"
