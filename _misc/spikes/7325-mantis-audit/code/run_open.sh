#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Opens a saved rig in a process that never loads Mantis (factory startup, scripts auto-run OFF). Headless, no GPU.
# usage: run_open.sh bfa|blender <blend> <script.py> [args...]
WW="$RIG_WORK\\7325_mantis_audit"
K="$1"; B="$2"; S="$3"; shift 3
if [ "$K" = "bfa" ]; then EXE="$BFORARTISTS"; export BLENDER_USER_RESOURCES="$WW\\userres_open_bfa";
else EXE="$BLENDER"; export BLENDER_USER_RESOURCES="$WW\\userres_open_blender"; fi
export MANTIS_WORK="$RIG_WORK/7325_mantis_audit"
export TEMP="$WW\\tmp" TMP="$WW\\tmp" PYTHONDONTWRITEBYTECODE=1
"$EXE" -b -Y --factory-startup --offline-mode --python-exit-code 1 "$B" --python "$S" -- "$@"
