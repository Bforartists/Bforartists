#!/bin/bash
# rb.sh <tag> <script> [args after --]   one headless Bforartists on a COPY of the rig, fresh user resources + temp in tmp/<tag> (removed after), log in logs/<tag>.log
V=$PUPPET_WORK/variety/rigcreator
TG=$1; SC=$2; shift 2
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/logs
cp $V/rig/rigcreator__biped_light.blend $V/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=${PUPPET_CODE:-$PUPPET_WORK/kit/v5_3/code} VARIETY=$V
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $V/logs/$TG.log 2>&1
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
