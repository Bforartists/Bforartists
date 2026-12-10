#!/bin/bash
# usage: run.sh <tag> <blend or -> <script> [args after --]
# one headless Bforartists (-b --factory-startup -t 1, no autoexec, no window). Fresh user resources and temp inside this folder (tmp/<tag>), log in logs/<tag>.log. A copy of the blend is opened.
V=$PUPPET_WORK/variety/tube
TG=$1; BL=$2; SC=$3; shift 3
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG
EXE="$BFORARTISTS/bin/bforartists.exe"
if [ "$BL" = "-" ]; then
  "$EXE" -b --factory-startup -t 1 --python-exit-code 1 --python "$SC" -- "$@" > $V/logs/$TG.log 2>&1
else
  cp "$BL" $V/tmp/$TG/rig.blend
  "$EXE" -b --factory-startup -t 1 $V/tmp/$TG/rig.blend --python-exit-code 1 --python "$SC" -- "$@" > $V/logs/$TG.log 2>&1
fi
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
