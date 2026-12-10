#!/bin/bash
# usage: run_bfa.sh <tag> <script> [args]  -- headless, factory startup, fresh user resources inside the review folder, no autoexec
RW=$PUPPET_WORK/pins/review
export PYTHONDONTWRITEBYTECODE=1
export BLENDER_USER_RESOURCES=$RW/tmp/userres_$1
export TEMP=$RW/tmp TMP=$RW/tmp
rm -rf "$RW/tmp/userres_$1"; mkdir -p "$RW/tmp/userres_$1"
T=$1; S=$2; shift 2
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup "$PUPPET_WORK/plain-chains/blends/A.blend" --python-exit-code 1 --python "$S" -- "$@" > "$RW/logs/$T.log" 2>&1
echo "exit $?"
