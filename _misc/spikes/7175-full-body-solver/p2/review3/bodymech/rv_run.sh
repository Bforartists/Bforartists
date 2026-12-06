#!/bin/bash
# usage: rv_run.sh <timeout s> <log name> <script (abs, or rel to p2)> <args...>   same as bodymech/run_bm.sh, logs in review3/bodymech
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/p2
B="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"
T=$1; L=$2; shift 2
timeout $T "$B" -b --factory-startup --disable-autoexec --python "$(cygpath -w $PWD/bodymech/kw.py)" -- "$@" > review3/bodymech/$L.out.txt 2> review3/bodymech/$L.err.txt
echo "exit $? ($L)"
