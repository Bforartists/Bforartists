#!/bin/bash
# usage: run.sh <tag> <plain|rigify> <script> [args after --]   one headless Bforartists (-b --factory-startup -t 1), fresh user-resources/temp folder review/tmp/<tag>, log review/logs/<tag>.log
# PUPPET_CODE selects the kit under test (default v5_1/code)
RV=$PUPPET_WORK/kit/v5_1/review
TG=$1; KD=$2; SC=$3; shift 3
if [ $KD = plain ]; then BL=$RV/rigs/plain_A.blend; else BL=$RV/rigs/rigify_light.blend; fi
rm -rf $RV/tmp/$TG; mkdir -p $RV/tmp/$TG/ures $RV/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/$TG/ures TEMP=$RV/tmp/$TG TMP=$RV/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BL" --python-exit-code 1 --python "$SC" -- $KD "$@" > $RV/logs/$TG.log 2>&1
echo "exit $? $TG"
