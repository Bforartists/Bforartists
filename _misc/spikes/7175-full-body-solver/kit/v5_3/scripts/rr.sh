#!/bin/bash
# review runner: rr.sh <tag> <plain|rigify> <v51|v52|codedir> <script> [args after --]
# one headless Bforartists (-b --factory-startup -t 1) on a COPY of the test rig (review/rigs), fresh user-resources + temp folder review/tmp/<tag> (deleted after), log review/logs/<tag>.log
RV=$PUPPET_WORK/kit/v5_3
TG=$1; KD=$2; CV=$3; SC=$4; shift 4
case $CV in v53) CD=$PUPPET_WORK/kit/v5_3/code;; v51) CD=$PUPPET_WORK/kit/v5_1/code;; v52) CD=$PUPPET_WORK/kit/v5_2/code;; *) CD=$CV;; esac
if [ $KD = plain ]; then BL=$RV/rigs/plain_A.blend; else BL=$RV/rigs/rigify_light.blend; fi
rm -rf $RV/tmp/$TG; mkdir -p $RV/tmp/$TG/ures $RV/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/$TG/ures TEMP=$RV/tmp/$TG TMP=$RV/tmp/$TG PUPPET_CODE=$CD
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BL" --python-exit-code 1 --python "$SC" -- $KD "$@" > $RV/logs/$TG.log 2>&1
rc=$?
rm -rf $RV/tmp/$TG
echo "exit $rc $TG"
