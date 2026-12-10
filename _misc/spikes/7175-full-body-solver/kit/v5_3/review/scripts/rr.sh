#!/bin/bash
# review runner: rr.sh <tag> <plain|rigify> <v51|v52|v53|codedir> <script> [args after --]
# one headless Bforartists (-b --factory-startup -t 1) on a COPY of the test rig (review/rigs), fresh user-resources + temp folder review/tmp/<tag> (deleted after), log review/logs/<tag>.log
# extra environment (e.g. PUPPET_TUNING=1 PUPPET_SOFT_REACH=0.02) is passed through by the caller.
RV=$PUPPET_WORK/kit/v5_3/review
W=$PUPPET_WORK/puppet-round
TG=$1; KD=$2; CV=$3; SC=$4; shift 4
case $CV in v51) CD=$W/v5_1/code;; v52) CD=$W/v5_2/code;; v53) CD=$W/v5_3/code;; *) CD=$CV;; esac
if [ $KD = plain ]; then BL=$RV/rigs/plain_A.blend; else BL=$RV/rigs/rigify_light.blend; fi
rm -rf $RV/tmp/$TG; mkdir -p $RV/tmp/$TG/ures $RV/logs
cp "$BL" $RV/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/$TG/ures TEMP=$RV/tmp/$TG TMP=$RV/tmp/$TG PUPPET_CODE=$CD
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- $KD "$@" > $RV/logs/$TG.log 2>&1
rc=$?
rm -rf $RV/tmp/$TG
echo "exit $rc $TG"
