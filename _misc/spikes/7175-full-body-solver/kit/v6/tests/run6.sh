#!/bin/bash
# run6.sh <tag> <blend> <code dir> <script> [args after --]   one headless Bforartists (-b --factory-startup, no autoexec, scripts disabled) on a COPY of the rig file; own user resources and temp in v6/tmp/<tag> (removed after); log in v6/results/logs/<tag>.log
V=$PUPPET_WORK/kit/v6
TG=$1; BL=$2; CD=$3; SC=$4; shift 4
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/results/logs
cp "$BL" $V/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=$CD
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $V/results/logs/$TG.log 2>&1
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
