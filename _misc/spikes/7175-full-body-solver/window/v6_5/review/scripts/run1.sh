#!/bin/bash
# RV65: run1.sh <CODEDIR> <TAG> <blend> <script.py> [args after --]  one headless Bforartists on a COPY of the blend; out review/out/<TAG>, log review/logs/<TAG>.log
RV=$PUPPET_WORK/window/v6_5/review
CODE=$1; TG=$2; RF=$3; SC=$4; shift 4
U=$RV/tmp/$TG; O=$RV/out/$TG; rm -rf "$U" "$O"; mkdir -p "$U/ures" "$O" "$RV/logs"; cp "$RF" "$U/rig.blend"
export PUPPET_CODE="$CODE" PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$U/ures" TEMP="$U" TMP="$U"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$U/rig.blend" --python-exit-code 1 --python "$SC" -- "$O" "$@" > "$RV/logs/$TG.log" 2>&1
rc=$?; [ -z "$KEEP" ] && rm -rf "$U"; echo "exit $rc $TG"
