#!/bin/bash
# usage: run_on_kit.sh <tag> <rig_tests.py|run_headless.py> <test> [options]   frozen kit through wrap_kit.py, add-on enabled (read-only private extension folder of the earlier review)
# env: RV_MAP (map path), RV_OUT (results dir), RV_GROUP (fk|ik|stored), RV_ADDON (on|off, default on)
RV=<work>/engines/rigcreator/review
TAG=$1; S=$2; T=$3; shift 3
MAP=${RV_MAP:-$RV/rig/map_tester.json}; OUT=${RV_OUT:-$RV/out/kit_on}
mkdir -p "$OUT"
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/userres_$TAG TEMP=$RV/tmp TMP=$RV/tmp RV_GROUP=${RV_GROUP:-stored}
export BLENDER_USER_EXTENSIONS="<work>/engines/rigcreator/userres_on/extensions"
mkdir -p "$BLENDER_USER_RESOURCES"
ADD="--addons bl_ext.user_default.rig_creator"; [ "${RV_ADDON:-on}" = "off" ] && ADD=""
"<bforartists>/bin/bforartists.exe" -b --factory-startup -t 1 $ADD "$RV/rig/rigcreator__biped_light.blend" --python-exit-code 1 --python "$RV/scripts/wrap_kit.py" -- "$S" "$T" "$MAP" "$OUT" "$RV/tmp" "$@" > "$OUT/$TAG.log" 2>&1
echo "exit $? $TAG"
