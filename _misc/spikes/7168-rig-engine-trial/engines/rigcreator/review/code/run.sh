#!/bin/bash
# usage: run.sh <ON|OFF> <blend or -> <script.py> [args...]   single thread, background, private user resources
R="<work>/engines/rigcreator/review"
export TEMP="$R/tmp" TMP="$R/tmp"
BL="<bforartists>/bin/bforartists.exe"
on="$1"; f="$2"; s="$3"; shift 3
if [ "$on" = "ON" ]; then export BLENDER_USER_RESOURCES="$R/userres_on"; AD="--addons bl_ext.user_default.rig_creator"; else export BLENDER_USER_RESOURCES="$R/userres_off"; AD=""; fi
if [ "$f" = "-" ]; then F=""; else F="$f"; fi
"$BL" -b -t 1 --factory-startup $AD $F --python-exit-code 1 --python "$s" -- "$@"
