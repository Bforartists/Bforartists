#!/bin/bash
# REVIEW: rr.sh <tag> <blend> <script> [args after --] : one headless Bforartists, own user-resources/temp under review/tmp/<tag>, log review/logs/<tag>.log
# (copy of the tester's arp/scripts/rr.sh with the review paths)
V=$PUPPET_WORK/variety/arp/review
TG=$1; BL=$2; SC=$3; shift 3
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/logs
cp "$BL" $V/tmp/$TG/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=${PUPPET_CODE:-$PUPPET_WORK/kit/v5_3/code}
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $V/logs/$TG.log 2>&1
rc=$?
rm -rf $V/tmp/$TG
echo "exit $rc $TG"
