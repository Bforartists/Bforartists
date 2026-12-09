#!/bin/bash
HERE="<work>/engines/cloudrig"
export BLENDER_USER_RESOURCES="$HERE/userres" TEMP="$HERE/tmp" TMP="$HERE/tmp"
id="$1"
"<bforartists>/bin/bforartists.exe" -b -t 1 --factory-startup "<rigs>/$id.blend" --python-exit-code 1 --python "$HERE/scripts/rebuild_cloudrig.py" -- "$HERE/configs/$id.json" "$HERE/results/rebuild__$id.json" "$HERE/tmp"
