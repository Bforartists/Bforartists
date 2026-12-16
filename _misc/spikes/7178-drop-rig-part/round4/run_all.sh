#!/bin/bash
# The headless set of round 4 (never a window, never a GPU). Writes results/*.json and logs/*.log. About 15 minutes.
W="$RIG_WORK/7178_drop_part_v4"
mkdir -p "$W/results" "$W/logs" "$W/tmp"
T="$W/tests"
run() { name="$1"; shift; bash "$W/run_bfa.sh" "$@" > "$W/logs/$name.log" 2>&1 || echo "FAILED $name"; }
runenv() { name="$1"; shift; env "$@" bash "$W/run_bfa.sh" 2>&1 > /dev/null; }
python "$W/bfa_rigging/tools/make_recipes.py" > "$W/logs/make_recipes.log" 2>&1
run make_parts - "$W/bfa_rigging/tools/make_parts.py"
rm -f "$W/bfa_rigging/parts.blend1"
# M1: the arm finder, final settings (proxy "auto"), both projections; then round 3's behaviour (never) and the proxy on every mesh (always) in perspective
for s in light heavy female male; do for m in persp ortho; do run "m1_${s}_$m" - "$T/m1_finder.py" $s $m; done; done
for mode in never always; do for s in light heavy female male; do BFA_PROXY=$mode run "m1_${s}_persp_$mode" - "$T/m1_finder.py" $s persp; done; done
BFA_MAXR=0.3 run m1_sculpt - "$T/m1_sculpt.py"
BFA_MAXR=0.3 BFA_PROXY=never run m1_sculpt_never - "$T/m1_sculpt.py"
BFA_MAXR=0.2 BFA_PROXY=never run m1_sculpt_never_r20 - "$T/m1_sculpt.py"
# M1: leg and spine parts
for s in light heavy female male; do for m in persp ortho; do run "m1_leg_${s}_$m" - "$T/m1_leg.py" $s $m; BFA_LEG_TRUNK=1 run "m1_leg_${s}_${m}_trunk" - "$T/m1_leg.py" $s $m; run "m1_spine_${s}_$m" - "$T/m1_spine.py" $s $m; done; done
# M2: build
run m2_socket_arm - "$T/m2_build.py" socket arm m2_socket_arm
run m2_socket_chain2 - "$T/m2_build.py" socket chain2 m2_socket_chain2
run m2_socket_chain3 - "$T/m2_build.py" socket chain3 m2_socket_chain3
run m2_socket_free - "$T/m2_build.py" socket_free arm
run m2_light - "$T/m2_build.py" light arm m2_light_arm
run m2_female - "$T/m2_build.py" female arm
run m2_sculpt3k - "$T/m2_build.py" sculpt3k arm m2_sculpt3k
run m2_sculpt198k - "$T/m2_build.py" sculpt198k arm m2_sculpt198k
run m2_wrist - "$T/m2_wrist.py"
# M6 (review round 4): tearing when posed, per body, and parts built before the spine; M7 scale / frame / mirror; M8 remove last
for s in light heavy female male; do run "m6_tears_$s" - "$T/m6_tears.py" $s flow final; run "m6_tears_${s}_arms_spine" - "$T/m6_tears.py" $s arms_spine final; run "m6_tears_${s}_leg_spine" - "$T/m6_tears.py" $s leg_spine final; done
run m7_scale - "$T/m7_scale.py"
run m8_remove - "$T/m8_remove.py"
# M4: the whole character, M5: a second arm, M5b: bind from the proxy against the automatic bind
for s in light heavy female male; do run "m4_flow_$s" - "$T/m4_flow.py" $s m4_$s; done
for s in light female; do run "m5_second_$s" - "$T/m5_second.py" $s; done
for c in light female sculpt3k sculpt198k; do for m in auto proxy; do run "m5_bind_${c}_$m" - "$T/m5_bind.py" $c $m; done; done
python "$T/m5_bind_compare.py" light female sculpt3k sculpt198k > "$W/logs/m5_bind_compare.log" 2>&1
# reopen in Bforartists and in plain Blender (-Y: no script runs), 0 text blocks expected
for n in m2_socket_arm m2_sculpt3k m2_sculpt198k m2_light_arm m4_light m4_heavy m4_female m4_male; do
  bash "$W/run_bfa.sh" "$W/tmp/$n.blend" "$T/m2b_reopen.py" "$W/results/m2b_${n}_bfa.json" > "$W/logs/m2b_${n}_bfa.log" 2>&1
  bash "$W/run_blender.sh" "$W/tmp/$n.blend" "$T/m2b_reopen.py" "$W/results/m2b_${n}_blender.json" > "$W/logs/m2b_${n}_blender.log" 2>&1
done
run m3_module - "$T/m3_module.py"
echo "run_all done"
