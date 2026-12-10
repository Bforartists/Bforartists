#!/bin/bash
# usage: run.sh <tag> <blend copy> <script> [args after --]   one headless Bforartists, own user-resources/temp folder under v5_1/tmp/<tag>, log in v5_1/logs/<tag>.log
# PUPPET_CODE selects the kit under test (default: v5_1/code). V51
W=$PUPPET_WORK/kit/v5_1
TG=$1; BL=$2; SC=$3; shift 3
mkdir -p $W/tmp/$TG $W/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/$TG TEMP=$W/tmp/$TG TMP=$W/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BL" --python-exit-code 1 --python "$SC" -- "$@" > $W/logs/$TG.log 2>&1
echo "exit $? $TG"
