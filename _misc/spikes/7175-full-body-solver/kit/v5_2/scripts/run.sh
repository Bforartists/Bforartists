#!/bin/bash
# usage: run.sh <tag> <plain|rigify> <script> [args after --]   one headless Bforartists (-b --factory-startup -t 1), fresh user-resources/temp folder v5_2/tmp/<tag>, log v5_2/logs/<tag>.log  V52
# PUPPET_CODE selects the kit under test (default v5_2/code)
W=$PUPPET_WORK/kit/v5_2
TG=$1; KD=$2; SC=$3; shift 3
if [ $KD = plain ]; then BL=$W/rigs/plain_A.blend; else BL=$W/rigs/rigify_light.blend; fi
rm -rf $W/tmp/$TG; mkdir -p $W/tmp/$TG/ures $W/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/$TG/ures TEMP=$W/tmp/$TG TMP=$W/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BL" --python-exit-code 1 --python "$SC" -- $KD "$@" > $W/logs/$TG.log 2>&1
echo "exit $? $TG"
