#!/bin/bash
# usage: bf.sh <tag> <script.py> [args...]   main build (default) ; BUILD=lite for the fixed Lite build. Fresh BLENDER_USER_RESOURCES per run.
W=/d/bfa_spikes_work/7175-settings/review
TAG=$1; SCRIPT=$2; shift 2
if [ "$BUILD" = "lite" ]; then EXE="/d/bfa_spikes_work/7251-fileopen/bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe"; else EXE="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"; fi
R=$W/tmp/res_${TAG}_$(date +%s%N); mkdir -p "$R"
export BLENDER_USER_RESOURCES=$(cygpath -w "$R")
timeout ${TMO:-3000} "$EXE" -b --factory-startup --python "$(cygpath -w $SCRIPT)" -- "$@" > $W/logs/$TAG.out.txt 2> $W/logs/$TAG.err.txt
echo "exit $? ($TAG)"
