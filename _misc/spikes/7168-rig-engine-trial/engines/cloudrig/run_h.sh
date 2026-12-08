#!/bin/bash
# usage: run_h.sh <id> <out> [extra harness args]
HERE="<work>/engines/cloudrig"
export BLENDER_USER_RESOURCES="$HERE/userres" TEMP="$HERE/tmp" TMP="$HERE/tmp"
id="$1"; out="$2"; shift 2
"<bforartists>/bin/bforartists.exe" -b -t 1 --factory-startup "<rigs>/$id.blend" --python-exit-code 1 --python "<work>/method/harness_v2.py" -- "$HERE/configs/$id.json" "$HERE/$out" --work "$HERE/tmp" "$@"
