#!/bin/bash
# usage: run.sh <code: v31|v4|patched> <script.py> <scene: walk|rigify|tentacle|none> [args...]
# runs one review probe headless (-b --factory-startup) against the chosen code folder; log in review/out/<script>_<scene>_<code>.log
R="$(cd "$(dirname "$0")/.." && pwd)"
B="$(cd "$R/.." && pwd)"
export TEMP="${MV_TMP:-${TMPDIR:-/tmp}}" TMP="${MV_TMP:-${TMPDIR:-/tmp}}" PYTHONDONTWRITEBYTECODE=1
case "$1" in
  v31) export MV_CODE="$B/../v3_1/code";;
  v4) export MV_CODE="$B/code";;
  patched) export MV_CODE="$R/code_patch";;
esac
EXE="${BFA_EXE:-$BFORARTISTS/bin/bforartists.exe}"
case "$3" in
  walk) SC="$B/scenes/biped_walk.blend";;
  rigify) SC="$B/scenes/rigify_arm_swing.blend";;
  tentacle) SC="$B/scenes/tentacle_wall.blend";;
  *) SC="";;
esac
LOG="$R/out/$(basename $2 .py)_$3_$1.log"
"$EXE" -b --factory-startup ${EXTRA_ARGS} $SC --python "$R/scripts/$2" -- "$3" "$1" "${@:4}" > "$LOG" 2>&1
grep -E "^(OK|BAD|==|RES|NOTE|INFO)|Traceback|Error" "$LOG"
