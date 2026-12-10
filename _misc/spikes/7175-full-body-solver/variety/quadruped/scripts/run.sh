#!/bin/bash
# usage: run.sh <tag> <blend> <script> [args after --]  (headless, own user-resources + temp, log in logs/<tag>.log). Env PUPPET_CODE selects the kit (default frozen v5_3).
W=$PUPPET_WORK/variety/quadruped
TG=$1; BL=$2; SC=$3; shift 3
rm -rf $W/tmp/$TG; mkdir -p $W/tmp/$TG/ures $W/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/$TG/ures TEMP=$W/tmp/$TG TMP=$W/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$BL" --python-exit-code 1 --python "$SC" -- "$@" > $W/logs/$TG.log 2>&1
rc=$?
echo "exit $rc $TG"
