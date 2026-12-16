#!/bin/bash
# usage: run_plain.sh <blend> <script> [args...]  plain Blender (daily build), headless, private settings and temp folders, the add-on is NOT present
W="$RIG_WORK\\wp_l_quickrig\\7292_bendy"
export BLENDER_USER_RESOURCES="$W\\userres_plain" TEMP="$W\\tmp" TMP="$W\\tmp" PYTHONDONTWRITEBYTECODE=1
B="$1"; S="$2"; shift 2
EXE="$BLENDER"
"$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
