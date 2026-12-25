#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# usage: run_bfa.sh <blend|-> <script> [args...]   (headless only, private settings and temp folders, never a GPU)
W="$(cd "$(dirname "$0")" && pwd -W)"
export BLENDER_USER_RESOURCES="${BFA_UR:-$W/userres_head}" TEMP="$W/tmp" TMP="$W/tmp" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$BLENDER_USER_RESOURCES" "$W/tmp"
B="$1"; S="$2"; shift 2
EXE="$BFORARTISTS"
if [ "$B" = "-" ]; then
 "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else
 "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
