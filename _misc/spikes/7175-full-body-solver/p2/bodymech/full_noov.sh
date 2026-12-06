#!/bin/bash
cd /c/3D_Stuff/bfa_spikes/7175-full-body-solver/p2
R=$(cygpath -w $PWD/results)
./bodymech/run_bm.sh 1500 full1_noov run_rig.py bodymech full "$R\run_bodymech.json" "Jack Controls"
./bodymech/run_bm.sh 1500 full2_noov run_rig.py bodymech2 full "$R\run_bodymech2.json" metarig_jack
./bodymech/run_bm.sh 1500 full3_noov run_rig.py bodymech3 full "$R\run_bodymech3.json" "Jill Controls"
echo done > bodymech/full_noov.done
