#!/bin/bash
# The headless tests of #7288 (the adjust mode round), run on the code of #7324. Headless only.
W="$RIG_WORK/7382_asset_entry"
T="$W/tests"
run() { name="$1"; shift; bash "$W/run_bfa.sh" "$@" > "$W/logs/$name.log" 2>&1 || echo "FAILED $name"; }
run g1_guess "$W/blend/arms_test.blend" "$T/g1_guess.py"
run a1_robot_headless - "$T/a1_robot_headless.py"
run a1_adjust_headless - "$T/a1_adjust_headless.py"
run g2_guards - "$T/g2_guards.py"
for m in bones optin; do run a5_foreign_$m "$W/blend/rigify_biped_light.blend" "$T/a5_foreign_headless.py" $m; done
for s in alien bones; do for m in heat none envelope; do run a23_${s}_$m - "$T/a23_headless.py" $s $m; done; done
for s in light female; do for k in on off; do run a6_rig_${s}_$k - "$T/a6_rig_headless.py" $s $k; done; done
echo "new headless done"
