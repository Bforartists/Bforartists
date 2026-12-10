#!/bin/bash
# REVIEW v6.1: run.sh <tag> <blend> <script> [args after --]   one headless Bforartists on a COPY of the blend (review/tmp/<tag>); log review/logs/<tag>.log
# env PUPPET_CODE (code dir under test) passes through (default: v6_2_window/code); <script> is a name in review/scripts or an absolute path (the builder's tests, output still under review/out)
RV=$PUPPET_WORK/window/v6_2/review
TG=$1; BL=$2; SC=$3; shift 3
case "$SC" in *:*|/*) SCP=$SC;; *) SCP=$RV/scripts/$SC;; esac
rm -rf $RV/tmp/$TG; mkdir -p $RV/tmp/$TG/ures $RV/logs $RV/out/$TG
cp "$BL" $RV/tmp/$TG/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/$TG/ures TEMP=$RV/tmp/$TG TMP=$RV/tmp/$TG
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SCP" -- $RV/out/$TG "$@" > $RV/logs/$TG.log 2>&1
rc=$?
[ -z "$KEEP" ] && rm -rf $RV/tmp/$TG
echo "exit $rc $TG"
