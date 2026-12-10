#!/bin/bash
# usage: run.sh <tag> <blend copy> <script> [args after --]   one headless Bforartists, own user-resources/temp folder, log in review/logs/<tag>.log
RV=$PUPPET_WORK/kit/v5/review
TG=$1; BL=$2; SC=$3; shift 3
mkdir -p $RV/tmp/$TG $RV/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/$TG TEMP=$RV/tmp/$TG TMP=$RV/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BL" --python-exit-code 1 --python "$SC" -- "$@" > $RV/logs/$TG.log 2>&1
echo "exit $? $TG"
