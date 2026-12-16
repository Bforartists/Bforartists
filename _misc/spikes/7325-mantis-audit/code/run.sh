#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Headless runner for spike #7325 (never initialises a GPU window; private settings and temp inside the work folder).
# usage: run.sh bfa|blender <script.py> [args...]
W="$RIG_WORK/7325_mantis_audit"
WW="$RIG_WORK\\7325_mantis_audit"
K="$1"; S="$2"; shift 2
if [ "$K" = "bfa" ]; then
  EXE="$BFORARTISTS"
  export BLENDER_USER_RESOURCES="$WW\\userres_bfa"
else
  EXE="$BLENDER"
  export BLENDER_USER_RESOURCES="$WW\\userres_blender"
fi
export MANTIS_REPO="${MANTIS_REPO:-$W/mantis_patched}"
export TEMP="$WW\\tmp" TMP="$WW\\tmp" PYTHONDONTWRITEBYTECODE=1 MANTIS_WORK="$W"
"$EXE" -b -Y --factory-startup --offline-mode --python-exit-code 1 --python "$S" -- "$@"
