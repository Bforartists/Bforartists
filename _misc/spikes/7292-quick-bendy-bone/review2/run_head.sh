#!/bin/bash
# review 2: headless run. usage: run_head.sh <builder|patched|plain> <script> [args]   (private settings and temp in review2)
R="$RIG_WORK\\wp_l_quickrig\\7292_bendy\\review2"
export BLENDER_USER_RESOURCES="$R\\userres_head" TEMP="$R\\tmp" TMP="$R\\tmp" PYTHONDONTWRITEBYTECODE=1
which="$1"; S="$2"; shift 2
EXE="$BFORARTISTS"
case "$which" in
  builder) export QB_DIR="$RIG_WORK\\wp_l_quickrig\\7292_bendy" QB_TAG=builder ;;
  patched) export QB_DIR="$R\\code_patched" QB_TAG=patched ;;
  custom) ;;
  plain) EXE="$BLENDER"; export BLENDER_USER_RESOURCES="$R\\userres_plain" QB_TAG=plain ;;
esac
"$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S" -- "$@"
