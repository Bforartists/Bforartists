#!/bin/bash
# rr.sh <tag> <rigfile> <script> [args after --]; reviewer runner. Own user-resources/temp per run under review/tmp/<tag>, no autoexec, factory startup, headless.
V=$PUPPET_WORK/variety/mixamo/review
TG=$1; BL=$2; SC=$3; shift 3
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/logs
cp "$BL" $V/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=${PUPPET_CODE:-$PUPPET_WORK/kit/v5_3/code}
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $V/logs/$TG.log 2>&1
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
