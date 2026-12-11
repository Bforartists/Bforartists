#!/bin/bash
# run.sh <tag> <blend> <script.py> [args after --]  one headless Bforartists on a COPY of the blend. env PUPPET_CODE = code dir (default review/item34/code)
V=$PUPPET_WORK/window/v6_3/review/item34
TG=$1; RF=$2; SC=$3; shift 3
case "$SC" in *:*|/*) SCP=$SC;; *) SCP=$V/scripts/$SC;; esac
rm -rf "$V/tmp/$TG"; mkdir -p "$V/tmp/$TG/ures" "$V/logs" "$V/out/$TG"
cp "$RF" "$V/tmp/$TG/rig.blend"
export PUPPET_CODE=${PUPPET_CODE:-$V/code} OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$V/tmp/$TG/ures" TEMP="$V/tmp/$TG" TMP="$V/tmp/$TG"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$V/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SCP" -- "$V/out/$TG" "$@" > "$V/logs/$TG.log" 2>&1
rc=$?; [ -z "$KEEP" ] && rm -rf "$V/tmp/$TG"; echo "exit $rc $TG"
