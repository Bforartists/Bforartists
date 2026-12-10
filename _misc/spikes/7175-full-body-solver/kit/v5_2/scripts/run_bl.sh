#!/bin/bash
# usage: run_bl.sh <tag> <blend copy> <script> [args after --]   one headless Bforartists, own user-resources/temp folder under v5_2/tmp/<tag>, log v5_2/logs/<tag>.log  V52
W=$PUPPET_WORK/kit/v5_2
TG=$1; BL=$2; SC=$3; shift 3
rm -rf $W/tmp/$TG; mkdir -p $W/tmp/$TG/ures $W/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/$TG/ures TEMP=$W/tmp/$TG TMP=$W/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BL" --python-exit-code 1 --python "$SC" -- "$@" > $W/logs/$TG.log 2>&1
echo "exit $? $TG"
