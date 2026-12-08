#!/bin/bash
# usage: run_kit_test.sh <tag> <rig_tests.py|run_headless.py> <test> [options]  the frozen kit (byte copy) on the review's rig copy and the tester's map
RV=<work>/engines/mixamo/review
TAG=$1; S=$2; T=$3; shift 3
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$RV/tmp/userres_$TAG TEMP=$RV/tmp TMP=$RV/tmp
mkdir -p "$BLENDER_USER_RESOURCES"
"<bforartists>/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/rig/mixamo__biped_light.blend" --python-exit-code 1 --python "$RV/frozen/$S" -- "$T" "$RV/rig/map_tester.json" "$RV/out/kit" "$RV/tmp" "$@" > "$RV/out/kit/$TAG.log" 2>&1
echo "exit $? $TAG"
