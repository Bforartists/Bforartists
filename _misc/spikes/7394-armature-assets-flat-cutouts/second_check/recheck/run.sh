#!/bin/bash
# usage: run.sh <blend|-> <script> [args]   headless, private settings and temp folders. EXEP=plain: plain Blender
R="$(cd "$(dirname "$0")" && pwd -W)"
export BLENDER_USER_RESOURCES="$R/userres" TEMP="$R/tmp" TMP="$R/tmp" PYTHONDONTWRITEBYTECODE=1
EXE="$BFORARTISTS"
[ "$EXEP" = plain ] && EXE="$BLENDER"
B="$1"; S="$2"; shift 2; F=(); [ "$B" != "-" ] && F=("$B")
exec "$EXE" -b -Y --python-use-system-env --factory-startup "${F[@]}" --python-exit-code 1 --python "$S" -- "$@"
