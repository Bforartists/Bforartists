#!/bin/bash
# 3D regression: the earlier 3D test cases, run once on the untouched previous add-on (see run_reg3d.sh); needs a reg3d/final folder with the add-on, tests, tools, blend, tmp, library
R="$(cd "$(dirname "$0")" && pwd -W)"; T=$R/reg3d/$1/tests; L=$R/reg3d/$1/logs
r() { n=$1; shift; bash $R/run.sh "$@" > $L/$n.log 2>&1; echo "$1 $n exit $?"; }
for s in light heavy female male; do for m in persp ortho; do r m1_${s}_$m - $T/m1_finder.py $s $m; r m1_leg_${s}_$m - $T/m1_leg.py $s $m; r m1_spine_${s}_$m - $T/m1_spine.py $s $m; done; done
r m2_light - $T/m2_build.py light arm m2_light_arm
r m2_female - $T/m2_build.py female arm
r m2_socket_arm - $T/m2_build.py socket arm m2_socket_arm
for s in light heavy female male; do r m4_flow_$s - $T/m4_flow.py $s m4_$s; done
for s in light female; do r m5_second_$s - $T/m5_second.py $s; done
r m7_scale - $T/m7_scale.py
r m8_remove - $T/m8_remove.py
r g1_guess $R/reg3d/$1/blend/Arms-v2.blend $T/g1_guess.py
r a1_robot - $T/a1_robot_headless.py
echo done
