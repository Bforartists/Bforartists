#!/bin/bash
: "${NS_WORK:?set NS_WORK to the work folder (it holds cpp, scripts, out, rigs)}"
: "${BFORARTISTS:?set BFORARTISTS to the Bforartists build folder}"
: "${PUPPET_CODE:?set PUPPET_CODE to the code folder of the puppet window v6.1}"
# run_bf_review.sh <tag> <blend in ../rigs> <script.py> [args]: one headless Bforartists (-b --factory-startup -t 1) on a fresh COPY of the blend,
# private BLENDER_USER_RESOURCES / TEMP inside review/work/tmp/<tag>; log review/work/logs/<tag>.log; output review/out/<tag>
W=$NS_WORK; RV=$W/review
TG=$1; RF=$2; SC=$3; shift 3
rm -rf "$RV/work/tmp/$TG"; mkdir -p "$RV/work/tmp/$TG/ures" "$RV/work/logs" "$RV/out/$TG"
cp "$W/rigs/$RF" "$RV/work/tmp/$TG/rig.blend"
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$RV/work/tmp/$TG/ures" TEMP="$RV/work/tmp/$TG" TMP="$RV/work/tmp/$TG"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PUPPET_CODE NS_SCRIPTS="$W/scripts" RV_SCRIPTS="$RV/scripts"
t0=$(date +%s)
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/work/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$RV/out/$TG" "$@" > "$RV/work/logs/$TG.log" 2>&1
rc=$?; [ -z "$KEEP" ] && rm -rf "$RV/work/tmp/$TG"; echo "exit $rc $TG $(( $(date +%s) - t0 ))s"
