#!/bin/bash
# Review 2: cost measurements on a quiet machine, sequential, with timeouts. Only runs processes it starts.
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/review2
B="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"; W=$(cygpath -w $PWD/work)
mkdir -p out/cost2
for spec in "plainskel|" "sky|$W\sky.blend" "cartoon|$W\cartoon.blend" "mrb|$W\mrb.blend" "rain|$W\rain_b1.blend" "rain|$W\rain.blend" "gamechar|"; do
  IFS='|' read -r k p <<< "$spec"; timeout 900 "$B" -b --factory-startup --python rv_cost.py -- $k "$p" > "out/cost2/cost_${k}_$(basename "$p" .blend).log" 2>&1
done
echo ALLDONE > out/cost2/done.txt
