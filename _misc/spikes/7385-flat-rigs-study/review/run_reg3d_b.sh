#!/bin/bash
# earlier 3D regression cases, run on a copy of the trial add-on; results are compared with the stored ones by compare3d.py
R=$RIG_WORK/flat_rigs_study/review; T=$R/reg3d/tests
r() { n=$1; shift; bash $R/run_bfa.sh "$@" > $R/logs/reg3d_$n.log 2>&1; echo "$n exit $?"; }
for s in light heavy female male; do for m in persp ortho; do r m1_leg_${s}_$m - $T/m1_leg.py $s $m; r m1_spine_${s}_$m - $T/m1_spine.py $s $m; done; done
for s in light heavy female male; do r m4_flow_$s - $T/m4_flow.py $s m4_$s; done
echo done
