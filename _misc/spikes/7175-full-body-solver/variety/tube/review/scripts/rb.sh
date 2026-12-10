#!/bin/bash
# rb.sh <tag> <rig file in review/rig or -> <script> [args after --]   one headless Bforartists (-b --factory-startup, no autoexec) on a COPY of the rig, fresh user resources + temp in review/tmp/<tag> (removed after), log in review/logs/<tag>.log
V=$PUPPET_WORK/variety/tube/review
TG=$1; RG=$2; SC=$3; shift 3
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=${PUPPET_CODE:-$PUPPET_WORK/kit/v5_3/code}
EXE="$BFORARTISTS/bin/bforartists.exe"
if [ "$RG" = "-" ]; then
  "$EXE" -b --factory-startup -t 1 --python-exit-code 1 --python "$V/scripts/$SC" -- "$@" > $V/logs/$TG.log 2>&1
else
  cp $V/rig/$RG.blend $V/tmp/$TG/rig.blend
  "$EXE" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$V/scripts/$SC" -- "$@" > $V/logs/$TG.log 2>&1
fi
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
