#!/bin/bash
# rb.sh <tag> <rig: rc|rigify> <script> [args after --]   one headless Bforartists on a COPY of the rig (review/rig/*), fresh user resources + temp in review/tmp/<tag> (removed after), log in review/logs/<tag>.log
V=$PUPPET_WORK/variety/rigcreator/review
TG=$1; RG=$2; SC=$3; shift 3
case $RG in rc) RF=rigcreator__biped_light.blend;; rigify) RF=rigify__biped_light.blend;; *) RF=$RG;; esac
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/logs
cp $V/rig/$RF $V/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=${PUPPET_CODE:-$PUPPET_WORK/kit/v5_3/code} VARIETY=$PUPPET_WORK/variety/rigcreator
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $V/logs/$TG.log 2>&1
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
