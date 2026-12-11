#!/bin/bash
# run1.sh <tag> <blend> <script.py> [args]  one headless run on a COPY of the blend; CODE under test = env CODE (default review/item1/code); out -> review/item1/out/<tag>, log -> review/item1/logs/<tag>.log
V=$PUPPET_WORK/window/v6_3/review/item1
TG=$1; RF=$2; SC=$3; shift 3
rm -rf "$V/tmp/$TG"; mkdir -p "$V/tmp/$TG/ures" "$V/logs" "$V/out/$TG"
cp "$RF" "$V/tmp/$TG/rig.blend"
export PUPPET_CODE="${CODE:-$V/code}"
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$V/tmp/$TG/ures" TEMP="$V/tmp/$TG" TMP="$V/tmp/$TG"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$V/out/$TG" "$@" > "$V/logs/$TG.log" 2>&1
rc=$?; [ -z "$KEEP" ] && rm -rf "$V/tmp/$TG"; echo "exit $rc $TG"
