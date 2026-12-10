#!/bin/bash
# chk6.sh <tag> <blend> <map> : the kit's map checker (check_map.run through run_headless.py) on a COPY of the rig, kit v6
V=$PUPPET_WORK/kit/v6; TG=$1; BL=$2; MAP=$3
rm -rf $V/tmp/$TG; mkdir -p $V/tmp/$TG/ures $V/results/check
cp "$BL" $V/tmp/$TG/rig.blend; md5sum "$BL" | cut -c1-32 > $V/results/check/$TG.md5_before
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/tmp/$TG/ures TEMP=$V/tmp/$TG TMP=$V/tmp/$TG PUPPET_CODE=$V/code
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python $V/code/run_headless.py -- check "$MAP" $V/results/check/$TG $V/tmp/$TG/w > $V/results/logs/chk_$TG.log 2>&1
echo "exit $? $TG"; md5sum "$BL" | cut -c1-32 > $V/results/check/$TG.md5_after; md5sum $V/tmp/$TG/rig.blend | cut -c1-32 > $V/results/check/$TG.md5_copy_after
rm -rf $V/tmp/$TG
