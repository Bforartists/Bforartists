#!/bin/bash
# usage: run.sh <blend> <script.py> [args...]
# env: ON=1 -> private resources with the add-on copied in (res_on); otherwise an empty private folder (res_off)
R="<work>/engines/mixamo/review"
if [ "$ON" = "1" ]; then export BLENDER_USER_RESOURCES="$R/res_on"; else export BLENDER_USER_RESOURCES="$R/res_off"; fi
export TEMP="$R/tmp" TMP="$R/tmp"
BLENDER="${BLENDER:-<bforartists>/bin/bforartists.exe}"
f="$1"; s="$2"; shift 2
"$BLENDER" -b -t 1 --factory-startup "$f" --python-exit-code 1 --python "$s" -- "$@"
