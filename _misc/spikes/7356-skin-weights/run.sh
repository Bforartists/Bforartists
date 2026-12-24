#!/bin/sh
# What it is: runs one script of this folder headless in Bforartists (issue #7356). Must never: open a window,
# enable scripts stored in files, or write settings into the source tree. Results of a step land beside it (see .gitignore).
# Usage: BFORARTISTS=<executable> [SKIN_RIGS=<folder>] [SKIN_WORK=<folder>] sh run.sh <script.py> [args]
: "${BFORARTISTS:?set BFORARTISTS to the Bforartists or Blender executable}"
W="${SKIN_WORK:-${TMPDIR:-/tmp}/skin_weights_7356}"
mkdir -p "$W/tmp" "$W/userres"
export TEMP="$W/tmp" TMP="$W/tmp" PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$W/userres"
S="$1"; shift
# the step scripts write beside their own folder; make those places
B="$(dirname "$S")/.."; mkdir -p "$B/results" "$B/tmp" "$B/out"
"$BFORARTISTS" -b --factory-startup --disable-autoexec --python-exit-code 1 --python "$S" -- "$@"
