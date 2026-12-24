#!/bin/bash
# The parts of run_all.sh that failed only because the reference files were missing at the first pass (copied since): M1 leg and spine, M6, M4. Headless.
W="$RIG_WORK/7382_asset_entry"
T="$W/tests"
run() { name="$1"; shift; bash "$W/run_bfa.sh" "$@" > "$W/logs/$name.log" 2>&1 || echo "FAILED $name"; }
for s in light heavy female male; do for m in persp ortho; do run "m1_leg_${s}_$m" - "$T/m1_leg.py" $s $m; BFA_LEG_TRUNK=1 run "m1_leg_${s}_${m}_trunk" - "$T/m1_leg.py" $s $m; run "m1_spine_${s}_$m" - "$T/m1_spine.py" $s $m; done; done
for s in light heavy female male; do run "m6_tears_$s" - "$T/m6_tears.py" $s flow final; run "m6_tears_${s}_arms_spine" - "$T/m6_tears.py" $s arms_spine final; run "m6_tears_${s}_leg_spine" - "$T/m6_tears.py" $s leg_spine final; done
for s in light heavy female male; do run "m4_flow_$s" - "$T/m4_flow.py" $s m4_$s; done
for n in m4_light m4_heavy m4_female m4_male; do
  bash "$W/run_bfa.sh" "$W/tmp/$n.blend" "$T/m2b_reopen.py" "$W/results/m2b_${n}_bfa.json" > "$W/logs/m2b_${n}_bfa.log" 2>&1
  bash "$W/run_blender.sh" "$W/tmp/$n.blend" "$T/m2b_reopen.py" "$W/results/m2b_${n}_blender.json" > "$W/logs/m2b_${n}_blender.log" 2>&1
done
echo "rest done"
