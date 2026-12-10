#!/bin/bash
# rr.sh <tag> <blend> <kit dir> <script> [args after --]  headless run on a COPY; own temp; log logs/<tag>.log
AC=$PUPPET_WORK/kit/v6/review/auto_check
TG=$1; BL=$2; CD=$3; SC=$4; shift 4
rm -rf $AC/tmp/$TG; mkdir -p $AC/tmp/$TG/ures $AC/logs
cp "$BL" $AC/tmp/$TG/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$AC/tmp/$TG/ures TEMP=$AC/tmp/$TG TMP=$AC/tmp/$TG PUPPET_CODE=$CD
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$AC/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$@" > $AC/logs/$TG.log 2>&1
rc=$?
rm -rf $AC/tmp/$TG
echo "exit $rc $TG"
