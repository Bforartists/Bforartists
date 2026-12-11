#!/bin/bash
# The headless set of round 3 (never a window, never a GPU). Writes results/*.json and logs/*.log. About 6 minutes.
W="$RIG_WORK/7178_drop_part_v3"
mkdir -p "$W/results" "$W/logs" "$W/tmp"
T="$W/tests"
run() { name="$1"; shift; bash "$W/run_bfa.sh" "$@" > "$W/logs/$name.log" 2>&1 || echo "FAILED $name"; }
run make_parts - "$W/bfa_rigging/tools/make_parts.py"
rm -f "$W/bfa_rigging/parts.blend1"          # Blender keeps a .blend1 backup when it overwrites
for s in light heavy female male; do for m in persp ortho; do run "m1_${s}_$m" - "$T/m1_finder.py" $s $m; done; done
run m1_sculpt - "$T/m1_sculpt.py"
run m2_socket_arm - "$T/m2_build.py" socket arm m2_socket_arm
run m2_socket_chain2 - "$T/m2_build.py" socket chain2 m2_socket_chain2
run m2_socket_chain3 - "$T/m2_build.py" socket chain3 m2_socket_chain3
run m2_socket_free - "$T/m2_build.py" socket_free arm
run m2_light - "$T/m2_build.py" light arm m2_light_arm
run m2_female - "$T/m2_build.py" female arm
run m2_sculpt3k - "$T/m2_build.py" sculpt3k arm m2_sculpt3k
run m2_sculpt198k - "$T/m2_build.py" sculpt198k arm
for n in m2_socket_arm m2_sculpt3k m2_light_arm; do
  bash "$W/run_bfa.sh" "$W/tmp/$n.blend" "$T/m2b_reopen.py" "$W/results/m2b_${n}_bfa.json" > "$W/logs/m2b_${n}_bfa.log" 2>&1
  bash "$W/run_blender.sh" "$W/tmp/$n.blend" "$T/m2b_reopen.py" "$W/results/m2b_${n}_blender.json" > "$W/logs/m2b_${n}_blender.log" 2>&1
done
run m2_wrist - "$T/m2_wrist.py"
run m3_module - "$T/m3_module.py"
run compare_shots - "$T/compare_shots.py"
echo "run_all done"
