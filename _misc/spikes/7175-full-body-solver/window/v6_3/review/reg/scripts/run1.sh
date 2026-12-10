#!/bin/bash
# run1.sh <CODEDIR> <LABEL> <TAG> <blend> <script.py> [args after --]
# one headless Bforartists on a COPY of the blend. out: review/reg/out/<LABEL>/<TAG>  log: review/reg/logs/<LABEL>/<TAG>.log  tmp: review/reg/tmp/<LABEL>/<TAG>
REG=$PUPPET_WORK/window/v6_3/review/reg
CODE=$1; LB=$2; TG=$3; RF=$4; SC=$5; shift 5
U=$REG/tmp/$LB/$TG; O=$REG/out/$LB/$TG
rm -rf "$U" "$O"; mkdir -p "$U/ures" "$O" "$REG/logs/$LB"
cp "$RF" "$U/rig.blend"
export PUPPET_CODE="$CODE" PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES="$U/ures" TEMP="$U" TMP="$U"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$U/rig.blend" --python-exit-code 1 --python "$SC" -- "$O" "$@" > "$REG/logs/$LB/$TG.log" 2>&1
rc=$?; [ -z "$KEEP" ] && rm -rf "$U"; echo "exit $rc $TG"
