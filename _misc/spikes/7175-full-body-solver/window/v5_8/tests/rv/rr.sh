#!/bin/bash
# reviewer's runner (v5.5 review): rr.sh <tag> <rig file> <script.py> [args after --]
# one headless Bforartists (-b --factory-startup -t 1) on a fresh COPY of the rig in review/tmp/<tag>, own user resources + temp there; log in review/logs/<tag>.log; the tmp folder is removed afterwards (KEEP=1 keeps it)
V=$PUPPET_WORK/window/v5_8/tests/rv_run
TG=$1; RF=$2; SC=$3; shift 3
rm -rf "$V/tmp/$TG"; mkdir -p "$V/tmp/$TG/ures" "$V/logs" "$V/out"
cp "$RF" "$V/tmp/$TG/rig.blend"
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$V/tmp/$TG/ures" TEMP="$V/tmp/$TG" TMP="$V/tmp/$TG"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > "$V/logs/$TG.log" 2>&1
rc=$?
[ -z "$KEEP" ] && rm -rf "$V/tmp/$TG"
echo "exit $rc $TG"
