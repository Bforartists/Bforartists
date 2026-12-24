#!/bin/bash
# usage: run.sh <blend|-> <script> [args...]   headless only, private settings and temp folders; RV_ADDON = folder that holds bfa_rigging; EXEP=plain for plain Blender
R="$(cd "$(dirname "$0")/.." && pwd -W)"
export BLENDER_USER_RESOURCES="$R/userres/head" TEMP="$R/tmp" TMP="$R/tmp" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$R/userres/head" "$R/tmp"
B="$1"; S="$2"; shift 2
EXE="$BFORARTISTS"
[ "$EXEP" = "plain" ] && EXE="$BLENDER"
[ "$B" = "-" ] && B=""
"$EXE" -b -Y --factory-startup ${B:+"$B"} --python-exit-code 1 --python "$S" -- "$@"
