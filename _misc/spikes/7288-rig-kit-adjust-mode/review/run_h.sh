#!/bin/bash
# Review: one headless run (private settings and temp folders inside the review folder, never a GPU).
# usage: run_h.sh <blend|-> <script relative to review/tests> [args...]   env CODE=patched loads review/code_patched instead of the builder's add-on
R="$RIG_WORK/7288_adjust_mode/review"
export BLENDER_USER_RESOURCES="$RIG_WORK\\7288_adjust_mode\\review\\userres_head"
export TEMP="$RIG_WORK\\7288_adjust_mode\\review\\tmp" TMP="$RIG_WORK\\7288_adjust_mode\\review\\tmp" PYTHONDONTWRITEBYTECODE=1
B="$1"; S="$R/tests/$2"; shift 2
EXE="${EXE:-$BFORARTISTS}"
if [ "$B" = "-" ]; then
 "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
else
 "$EXE" -b -Y --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
fi
