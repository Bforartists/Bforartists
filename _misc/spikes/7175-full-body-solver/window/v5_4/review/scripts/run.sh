#!/bin/bash
# review runner: run.sh <blend> <script.py> <tag> [args after --]   headless, factory startup, fresh user resources per run
RV=$PUPPET_WORK/window/v5_4/review
BLEND=$1; SCRIPT=$2; TAG=$3; shift 3
U=$RV/tmp/u_$TAG; rm -rf "$U"; mkdir -p "$U" $RV/out $RV/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BLEND" --python-exit-code 1 --python "$SCRIPT" -- "$@" > $RV/logs/$TAG.log 2>&1
echo "exit $? ($TAG)"
