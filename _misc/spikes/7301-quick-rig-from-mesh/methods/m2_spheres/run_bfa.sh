#!/bin/bash
# usage: run_bfa.sh script.py [args after --]   (Bforartists headless, private user/tmp folders inside this folder)
HERE="$RIG_WORK/wp_l_quickrig/methods/m2_spheres"
mkdir -p "$HERE/run/user" "$HERE/tmp"
export BLENDER_USER_RESOURCES="$HERE/run/user"
export TEMP="$HERE/tmp"; export TMP="$HERE/tmp"
S="$1"; shift
"$BFORARTISTS" -b -Y --factory-startup --python-exit-code 1 --python "$HERE/$S" -- "$@"
