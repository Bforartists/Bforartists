#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325: headless runner. Private settings and temp inside the review folder, --offline-mode, -Y (auto-run of
# scripts in files OFF), no GPU.
# usage: run.sh bfa|blender <script.py> [blend] -- [args...]   (a blend, when given, is opened before the script)
R="$RIG_WORK/7325_mantis_audit/review"
RW="$RIG_WORK\\7325_mantis_audit\\review"
K="$1"; S="$2"; shift 2
B=""
if [ "$1" != "--" ] && [ -n "$1" ]; then B="$1"; shift; fi
[ "$1" = "--" ] && shift
if [ "$K" = "bfa" ]; then
  EXE="$BFORARTISTS"
else
  EXE="$BLENDER"
fi
U="${USERRES:-userres_$K}"
export BLENDER_USER_RESOURCES="$RW\\$U"
export MANTIS_REPO="$RIG_WORK/7325_mantis_audit/mantis_patched"
export TEMP="$RW\\tmp" TMP="$RW\\tmp" PYTHONDONTWRITEBYTECODE=1 REVIEW_DIR="$R"
mkdir -p "$R/$U" "$R/tmp"
if [ -n "$B" ]; then
  "$EXE" -b -Y --factory-startup --offline-mode --python-exit-code 1 "$B" --python "$S" -- "$@"
else
  "$EXE" -b -Y --factory-startup --offline-mode --python-exit-code 1 --python "$S" -- "$@"
fi
