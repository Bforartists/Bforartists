#!/bin/bash
# REVIEW v6: rr.sh <tag> <blend> <kit: v53|v6|patch|dir> <script> [args after --]
# one headless Bforartists (-b --factory-startup: no autoexec, no add-ons) on a COPY of the rig file in review/tmp/<tag>; own user resources and temp; log in review/out/logs/<tag>.log
# extra environment (PUPPET_* switches) is passed through from the caller (export PUPPET_TUNING=1 for the kit's tuning switches)
RV=$PUPPET_WORK/window/v6_0/review/kit; RVR=$PUPPET_WORK/kit/v6/review
TG=$1; BL=$2; KIT=$3; SC=$4; shift 4
case $KIT in v53) CD=$RVR/kit_v53_snapshot;; v6) CD=$RVR/kit_v6_snapshot;; patch) CD=$RVR/code_patch;; v61) CD=$PUPPET_WORK/window/v6_0/code;; *) CD=$KIT;; esac
rm -rf $RV/tmp/$TG; mkdir -p $RV/tmp/$TG/ures $RV/out/logs
cp "$BL" $RV/tmp/$TG/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/$TG/ures TEMP=$RV/tmp/$TG TMP=$RV/tmp/$TG PUPPET_CODE=$CD
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $RV/out/logs/$TG.log 2>&1
rc=$?
rm -rf $RV/tmp/$TG
echo "exit $rc $TG"
