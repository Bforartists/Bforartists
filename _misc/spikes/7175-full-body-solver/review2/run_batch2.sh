#!/bin/bash
# Review 2: second batch, sequential, each with a timeout. Only runs processes it starts.
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/review2
B="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"; W=$(cygpath -w $PWD/work); O=$(cygpath -w $PWD/out)
timeout 900 "$B" -b --factory-startup --python rv_drive.py -- rain "$W\rain_b1.blend" "$O\rain_b1_fix.json" rain_fix > out/rain_b1_fix.log 2>&1
timeout 1200 "$B" -b --factory-startup --python rv_drive.py -- gamechar "" "$O\gamechar_fix_root.json" gamechar_fix_root > out/gamechar_fix_root.log 2>&1
timeout 1200 "$B" -b --factory-startup --python rv_drive.py -- gamechar "" "$O\gamechar_fix.json" gamechar_fix > out/gamechar_fix.log 2>&1
timeout 600 "$B" -b --factory-startup --python rv_guess_ablate.py -- rain "$W\rain_b1.blend" > out/abl_rain.log 2>&1
timeout 600 "$B" -b --factory-startup --python rv_guess_ablate.py -- gamechar "" > out/abl_gamechar.log 2>&1
for spec in "plainskel|" "sky|$W\sky.blend" "cartoon|$W\cartoon.blend" "mrb|$W\mrb.blend" "rain|$W\rain_b1.blend" "rain|$W\rain.blend" "gamechar|"; do
  IFS='|' read -r k p <<< "$spec"; timeout 900 "$B" -b --factory-startup --python rv_cost.py -- $k "$p" > "out/cost_${k}_$(basename "$p" .blend).log" 2>&1
done
echo ALLDONE > out/batch2_done.txt
