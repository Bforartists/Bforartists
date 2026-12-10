#!/bin/bash
# reviewer's Rigify-specific scripts (copied from the v2 review), run on the v3 code. usage: run_ref.sh <tag> <script.py> [args]   env REVIEW_CODE_DIR, REVIEW_MAP, REVIEW_TAG optional
V=$PUPPET_WORK/kit/v4
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$V/userres_ref_$1 TEMP=$V/tmp TMP=$V/tmp
mkdir -p "$BLENDER_USER_RESOURCES"; TAG=$1; S=$2; shift 2
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $PUPPET_RIGS/rigify__biped_light.blend --python-exit-code 1 --python "$V/ref_scripts/$S" -- "$@" > "$V/logs/ref_$TAG.log" 2>&1
echo "exit $? $TAG"
