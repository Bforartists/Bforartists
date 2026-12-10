#!/bin/bash
# reviewer runner: run.sh <tag> <blend> <script> [args after --]. Headless, factory startup, fresh user-resources + temp per run (review/tmp/<tag>), log review/logs/<tag>.log
# PUPPET_CODE selects the kit (default frozen v5_3, read only); a patched copy lives in review/code_*.
RV=$PUPPET_WORK/variety/quadruped/review
TG=$1; BL=$2; SC=$3; shift 3
rm -rf $RV/tmp/$TG; mkdir -p $RV/tmp/$TG/ures $RV/logs
cp "$BL" $RV/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/$TG/ures TEMP=$RV/tmp/$TG TMP=$RV/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $RV/logs/$TG.log 2>&1
rc=$?
rm -rf $RV/tmp/$TG
echo "exit $rc $TG"
