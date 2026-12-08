#!/bin/bash
# usage: run_rebuild.sh <id> [scenarios]
W="<work>/engines/rigify"
export BLENDER_USER_RESOURCES="$W/userres" TEMP="$W/tmp" TMP="$W/tmp"
B="<bforartists>/bin/bforartists.exe"
"$B" -b -t 1 --factory-startup "<rigs>/$1.blend" --python-exit-code 1 --python "$W/scripts/rebuild_rigify_op.py" -- "$W/configs/$1.json" "$W/results/rebuild__$1$SUF.json" "$W/work" $2
