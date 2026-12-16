#!/bin/bash
# review/run.sh <script.py> <tag> [blend|-] [-- args]  headless bforartists, private user folder (reviewer's copy of the builder's run.sh)
W=$PUPPET_WORK/face_bendy_probe/review; S=$1; TAG=$2; B=$3; shift 3
U=$W/tmp/u_$TAG; rm -rf $U; mkdir -p $U
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
EXE="$BFORARTISTS/bin/bforartists.exe"
if [ -n "$B" ] && [ "$B" != "-" ]; then "$EXE" -b --factory-startup -t 1 "$B" --python-exit-code 1 --python $W/scripts/$S -- "$@" > $W/logs/$TAG.log 2>&1
else "$EXE" -b --factory-startup -t 1 --python-exit-code 1 --python $W/scripts/$S -- "$@" > $W/logs/$TAG.log 2>&1; fi
echo "exit $? ($TAG)"
