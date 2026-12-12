#!/bin/bash
: "${NS_WORK:?set NS_WORK to the work folder (it holds cpp, scripts, out, rigs)}"
: "${BFORARTISTS:?set BFORARTISTS to the Bforartists build folder}"
: "${PUPPET_CODE:?set PUPPET_CODE to the code folder of the puppet window v6.1}"
# run_bf.sh <tag> <blend (in rigs/)> <script.py> [args after --]   one headless Bforartists (-b --factory-startup -t 1) on a fresh COPY of the blend; log in work/logs/<tag>.log
W=$NS_WORK
TG=$1; RF=$2; SC=$3; shift 3
rm -rf "$W/work/tmp/$TG"; mkdir -p "$W/work/tmp/$TG/ures" "$W/work/logs" "$W/out/$TG"
cp "$W/rigs/$RF" "$W/work/tmp/$TG/rig.blend"
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$W/work/tmp/$TG/ures" TEMP="$W/work/tmp/$TG" TMP="$W/work/tmp/$TG"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PUPPET_CODE
export NS_SCRIPTS="$W/scripts" NS_OUT="$W/out/$TG"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$W/work/tmp/$TG/rig.blend" --python-exit-code 1 --python "$SC" -- "$W/out/$TG" "$@" > "$W/work/logs/$TG.log" 2>&1
rc=$?; [ -z "$KEEP" ] && rm -rf "$W/work/tmp/$TG"; echo "exit $rc $TG"
