#!/bin/bash
# usage: run.sh <file id> <script> [args after --]
W="<work>/engines/rigify/review"
export BLENDER_USER_RESOURCES="$W/userres" TEMP="$W/tmp" TMP="$W/tmp"
B="<bforartists>/bin/bforartists.exe"
F="<rigs>/$1.blend"
S="$W/scripts/$2"
shift 2
"$B" -b -t 1 --factory-startup "$F" --python-exit-code 1 --python "$S" -- "$@"
