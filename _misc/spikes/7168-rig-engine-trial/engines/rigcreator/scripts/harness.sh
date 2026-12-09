#!/bin/bash
# usage: harness.sh <id> <out.json> <ON|OFF> [extra harness args]   (one process, single thread, add-on OFF unless ON)
HERE="<work>/engines/rigcreator"
id="$1"; out="$2"; on="$3"; shift 3
export TEMP="$HERE/tmp" TMP="$HERE/tmp"
BL="<bforartists>/bin/bforartists.exe"
if [ "$on" = "ON" ]; then export BLENDER_USER_RESOURCES="$HERE/userres_on"; AD="--addons bl_ext.user_default.rig_creator"; else export BLENDER_USER_RESOURCES="$HERE/userres"; AD=""; fi
"$BL" -b -t 1 --factory-startup $AD "<rigs>/$id.blend" --python-exit-code 1 --python <work>/method/harness_v2.py -- "${CFGDIR:-$HERE/configs}/$id.json" "$out" --work "$HERE/work/h_$id" "$@"
