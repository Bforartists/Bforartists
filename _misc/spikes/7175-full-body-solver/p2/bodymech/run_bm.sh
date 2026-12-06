#!/bin/bash
# usage: run_bm.sh <timeout s> <log name> <script rel to p2> <args...>   (headless, auto exec off, kills only its own process via timeout)
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/p2
B="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"
T=$1; L=$2; shift 2
timeout $T "$B" -b --factory-startup --disable-autoexec --python "$(cygpath -w $PWD/bodymech/kw.py)" -- "$@" > bodymech/log_$L.out.txt 2> bodymech/log_$L.err.txt
echo "exit $? ($L)"
