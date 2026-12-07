#!/bin/bash
# usage: bf.sh <tag> <script.py> [args...]  -> runs the main build headless with a fresh BLENDER_USER_RESOURCES on D:
# logs: logs/<tag>.out.txt / .err.txt ; kill only own PID via timeout
W=/d/bfa_spikes_work/7171-measure/per_rig/cartoon/review
TAG=$1; SCRIPT=$2; shift 2
EXE="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"
R=$W/tmp/res_${TAG}_$(date +%s%N); mkdir -p "$R"
export BLENDER_USER_RESOURCES=$(cygpath -w "$R")
export TMP=$(cygpath -w $W/tmp) TEMP=$(cygpath -w $W/tmp)
timeout ${TMO:-3000} "$EXE" -b --factory-startup --disable-autoexec --python "$(cygpath -w $SCRIPT)" -- "$@" > $W/logs/$TAG.out.txt 2> $W/logs/$TAG.err.txt
echo "exit $? ($TAG)"
rm -rf "$R"
