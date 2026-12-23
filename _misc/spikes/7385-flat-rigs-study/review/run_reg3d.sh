#!/bin/bash
# earlier 3D regression cases, run on a copy of the trial add-on; results are compared with the stored ones by compare3d.py
R=$RIG_WORK/flat_rigs_study/review; T=$R/reg3d/tests
r() { n=$1; shift; bash $R/run_bfa.sh "$@" > $R/logs/reg3d_$n.log 2>&1; echo "$n exit $?"; }
for s in light heavy female male; do for m in persp ortho; do r m1_${s}_$m - $T/m1_finder.py $s $m; r m1_leg_${s}_$m - $T/m1_leg.py $s $m; r m1_spine_${s}_$m - $T/m1_spine.py $s $m; done; done
r m2_light - $T/m2_build.py light arm m2_light_arm
r m2_female - $T/m2_build.py female arm
r m2_socket_arm - $T/m2_build.py socket arm m2_socket_arm
for s in light heavy female male; do r m4_flow_$s - $T/m4_flow.py $s m4_$s; done
for s in light female; do r m5_second_$s - $T/m5_second.py $s; done
r m7_scale - $T/m7_scale.py
r m8_remove - $T/m8_remove.py
r g1_guess $R/reg3d/blend/Arms-v2.blend $T/g1_guess.py
r a1_robot - $T/a1_robot_headless.py
echo done
