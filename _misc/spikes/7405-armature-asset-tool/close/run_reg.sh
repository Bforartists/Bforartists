#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# The 41 earlier 3D result files and the flat sets, on the add-on folder given (copied over regress/new and flatreg/new). usage: run_reg.sh <add-on folder> <tag>
W="$(cd "$(dirname "$0")" && pwd -W)"; SRC="$1"; TAG="$2"
rm_none=1
mkdir -p "$W/regress/$TAG" "$W/flatreg/$TAG"
for d in tests blend tools library; do cp -r "$W/regress/new/$d" "$W/regress/$TAG/" 2>/dev/null; done
mkdir -p "$W/regress/$TAG/logs" "$W/regress/$TAG/results"; cp "$W"/regress/new/results/ref_*.json "$W/regress/$TAG/results/" 2>/dev/null; mkdir -p "$W/regress/$TAG/results" "$W/regress/$TAG/tmp" "$W/regress/$TAG/bfa_rigging"; cp -r "$W/$SRC/." "$W/regress/$TAG/bfa_rigging/"
for d in tests blend tools intree reg3d; do cp -r "$W/flatreg/new/$d" "$W/flatreg/$TAG/" 2>/dev/null; done
mkdir -p "$W/flatreg/$TAG/logs" "$W/flatreg/$TAG/results/posed"
T="$W/regress/$TAG/tests"; L="$W/regress/$TAG/logs"
export BFA_UR="$W/userres/reg_$TAG"
r() { n=$1; shift; bash "$W/run_bfa.sh" "$@" > "$L/$n.log" 2>&1; echo "$1 $n exit $?"; }
for s in light heavy female male; do for m in persp ortho; do r m1_${s}_$m - $T/m1_finder.py $s $m; r m1_leg_${s}_$m - $T/m1_leg.py $s $m; r m1_spine_${s}_$m - $T/m1_spine.py $s $m; done; done
r m2_light - $T/m2_build.py light arm m2_light_arm
r m2_female - $T/m2_build.py female arm
r m2_socket_arm - $T/m2_build.py socket arm m2_socket_arm
for s in light heavy female male; do r m4_flow_$s - $T/m4_flow.py $s m4_$s; done
for s in light female; do r m5_second_$s - $T/m5_second.py $s; done
r m7_scale - $T/m7_scale.py
r m8_remove - $T/m8_remove.py
r g1_guess "$W/regress/$TAG/blend/Arms-v2.blend" $T/g1_guess.py
r a1_robot - $T/a1_robot_headless.py
F="$W/flatreg/$TAG"; T="$F/tests"; L="$F/logs"
export BFA_UR="$W/userres/flat_$TAG" RV_ADDON="$W/regress/$TAG"
for s in simple hard new; do r f_$s - $T/f_finder.py $s; done
r t_build - $T/t_build.py
r t_parents - $T/t_parents.py
r t_guards - $T/t_guards.py
r t_same - $T/t_same.py $TAG
echo done
