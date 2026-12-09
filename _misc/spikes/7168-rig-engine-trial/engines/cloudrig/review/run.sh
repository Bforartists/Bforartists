#!/bin/bash
# usage: run.sh <blend file (path or split id)> <script> [script args...]
RV="<work>/engines/cloudrig/review"
export BLENDER_USER_RESOURCES="$RV/userres" TEMP="$RV/tmp" TMP="$RV/tmp"
f="$1"; s="$2"; shift 2
case "$f" in *.blend) ;; *) f="<rigs>/$f.blend";; esac
"<bforartists>/bin/bforartists.exe" -b -t 1 --factory-startup "$f" --python-exit-code 1 --python "$RV/scripts/$s" -- "$@"
