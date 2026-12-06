#!/bin/bash
# Review 2: Rain runs, one after the other, each with a timeout. Only runs processes it starts.
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/review2
B="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"; W=$(cygpath -w $PWD/work); O=$(cygpath -w $PWD/out)
timeout 900 "$B" -b --factory-startup --python rv_drive.py -- rain "$W\rain_b1.blend" "$O\rain_b1_spike.json" spike > out/rain_b1_spike.log 2>&1
timeout 900 "$B" -b --factory-startup --python rv_drive.py -- rain "$W\rain.blend" "$O\rain_lib_spike.json" spike > out/rain_lib_spike.log 2>&1
timeout 900 "$B" -b --factory-startup --python rv_drive.py -- rain "$W\rain_b1.blend" "$O\rain_b1_fix_root.json" rain_fix_root > out/rain_b1_fix_root.log 2>&1
timeout 900 "$B" -b --factory-startup --python rv_drive.py -- rain "$W\rain_b1.blend" "$O\rain_b1_fix.json" rain_fix > out/rain_b1_fix.log 2>&1
echo ALLDONE > out/rain_done.txt
