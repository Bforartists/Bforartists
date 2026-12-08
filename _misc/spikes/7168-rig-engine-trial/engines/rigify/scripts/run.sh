#!/bin/bash
# usage: run.sh <id> <out suffix> [extra harness args]   (one process at a time, single thread)
W="<work>/engines/rigify"
export BLENDER_USER_RESOURCES="$W/userres" TEMP="$W/tmp" TMP="$W/tmp"
B="<bforartists>/bin/bforartists.exe"
id="$1"; suf="$2"; shift 2
"$B" -b -t 1 --factory-startup "<rigs>/$id.blend" --python-exit-code 1 --python "$W/harness_v2.py" -- "$W/configs/$id.json" "$W/results/$id$suf.json" --work "$W/work" "$@"
