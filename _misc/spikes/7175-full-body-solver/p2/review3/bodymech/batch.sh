#!/bin/bash
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/p2/review3/bodymech
D=$(cygpath -w $PWD); R2=$(cygpath -w /c/3D_Stuff/bfa_spikes/7175-full-body-solver/review2)
B="/c/3D_Stuff/bfa_build_windows_Release_x64_vc17_Release/bin/bforartists.exe"
./rv_run.sh 1500 full1 run_rig.py bodymech full "$D\run_bodymech.json" "Jack Controls"
BM_ARM="Jill Controls" ./rv_run.sh 1500 full3 run_rig.py bodymech3 full "$D\run_bodymech3.json" "Jill Controls"
BM_ARM=metarig_jack ./rv_run.sh 1500 full2 run_rig.py bodymech2 full "$D\run_bodymech2.json" metarig_jack
./rv_run.sh 600 abl1 "$R2\rv_guess_ablate.py" bodymech ""
BM_ARM="Jill Controls" ./rv_run.sh 600 abl3 "$R2\rv_guess_ablate.py" bodymech3 ""
BM_ARM=metarig_jack ./rv_run.sh 600 abl2 "$R2\rv_guess_ablate.py" bodymech2 ""
./rv_run.sh 600 cost1 "$D\rv_cost.py" bodymech ""
BM_ARM="Jill Controls" ./rv_run.sh 600 cost3 "$D\rv_cost.py" bodymech3 ""
BM_ARM=metarig_jack ./rv_run.sh 600 cost2 "$D\rv_cost.py" bodymech2 ""
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/p2
timeout 1500 "$B" -b --factory-startup --disable-autoexec --python "$(cygpath -w $PWD/run_rig.py)" -- sky full "$D\run_sky.json" > review3/bodymech/sky.out.txt 2> review3/bodymech/sky.err.txt
echo "sky exit $?"
echo batch done
