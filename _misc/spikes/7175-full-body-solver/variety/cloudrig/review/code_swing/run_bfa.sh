#!/bin/bash
# usage: run_bfa.sh <blend> <script> [args...]
# Runs one headless Bforartists. Set WORK to your own work folder (user resources and temp live there). Never uses --enable-autoexec.
WORK=${WORK:-$PUPPET_WORK/kit/v5} # V5
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$WORK/userres_${TAG:-a}
export TEMP=$WORK/tmp TMP=$WORK/tmp
B=$1; S=$2; shift 2
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$B" --python-exit-code 1 --python "$S" -- "$@"
