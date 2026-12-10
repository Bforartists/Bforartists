#!/bin/bash
# rb.sh <tag> <blend> <script> [args after --]   one headless bforartists, own user resources + temp under variety/mixamo/tmp/<tag>, no autoexec
V=$PUPPET_WORK/variety/mixamo
TG=$1; BL=$2; SC=$3; shift 3
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/logs
cp "$BL" $V/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $V/logs/$TG.log 2>&1
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
