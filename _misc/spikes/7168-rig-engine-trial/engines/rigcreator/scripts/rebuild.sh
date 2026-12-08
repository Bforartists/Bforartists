#!/bin/bash
# usage: rebuild.sh <chain|template> <id> <variant>
HERE="<work>/engines/rigcreator"
export BLENDER_USER_RESOURCES="$HERE/userres_on" TEMP="$HERE/tmp" TMP="$HERE/tmp"
"<bforartists>/bin/bforartists.exe" -b -t 1 --factory-startup --addons bl_ext.user_default.rig_creator "<rigs>/$2.blend" --python-exit-code 1 --python "$HERE/scripts/rebuild_rc.py" -- $1 "$HERE/configs/$2.json" "$HERE/results/rebuild__$2.json" $3
