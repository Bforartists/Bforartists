#!/bin/bash
# Review of #7292: usage run_head.sh <bfa|plain> <blend|-> <script> [args...]   headless only, private settings and temp folders in review/, no GPU.
R="$RIG_WORK\\wp_l_quickrig\\7292_bendy\\review"
export BLENDER_USER_RESOURCES="$R\\userres_head" TEMP="$R\\tmp" TMP="$R\\tmp" PYTHONDONTWRITEBYTECODE=1
P="$1"; B="$2"; S="$3"; shift 3
if [ "$P" = "plain" ]; then EXE="$BLENDER";
else EXE="$BFORARTISTS"; fi
if [ "$B" = "-" ]; then "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@";
else "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"; fi
