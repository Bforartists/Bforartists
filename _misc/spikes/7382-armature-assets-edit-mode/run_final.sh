#!/bin/bash
# The final pass on the final code, one thing at a time: round 4's headless set, the new headless tests, round 4's live set on both backends, the new live tests on both backends.
W="$RIG_WORK/7382_asset_entry"
cd "$W"
mkdir -p results/live logs
echo "start $(date -Iseconds)" > logs/final_progress.txt
bash run_all.sh > logs/final_run_all.txt 2>&1
echo "headless set done $(date -Iseconds)" >> logs/final_progress.txt
T="$W/tests"
run() { name="$1"; shift; bash "$W/run_bfa.sh" "$@" > "$W/logs/$name.log" 2>&1 || echo "FAILED $name" >> logs/final_progress.txt; }
run g1_guess "$W/blend/arms_test.blend" "$T/g1_guess.py"
run a1_robot_headless - "$T/a1_robot_headless.py"
run a1_adjust_headless - "$T/a1_adjust_headless.py"
for m in bones optin; do run a5_foreign_$m "$W/blend/rigify_biped_light.blend" "$T/a5_foreign_headless.py" $m; done
for s in alien bones; do for m in heat none envelope; do run a23_${s}_$m - "$T/a23_headless.py" $s $m; done; done
for s in light female; do for k in on off; do run a6_rig_${s}_$k - "$T/a6_rig_headless.py" $s $k; done; done
echo "new headless done $(date -Iseconds)" >> logs/final_progress.txt
for be in opengl vulkan; do
  powershell -NoProfile -File run_live_set.ps1 -Backend $be > logs/final_live_set_$be.txt 2>&1
  echo "round-4 live set $be done $(date -Iseconds)" >> logs/final_progress.txt
  R() { tag="$1"; script="$2"; blend="$3"; extra="$4"; w="$5"; rm -f "results/live/${tag}_${be}.json"
        powershell -NoProfile -File run_one.ps1 -Backend $be -Script $script -Tag $tag -Blend $blend -PreWrite ${extra:+-Extra $extra} ${w:+-WinW $w} > "logs/final_${tag}_${be}.txt" 2>&1
        echo "$tag $be $(date -Iseconds)" >> logs/final_progress.txt; }
  R a4 live_a4.py mesh__biped_light.blend
  R a4b live_a4b.py mesh__biped_light.blend
  R a1 live_a1.py arms_test.blend
  R a2 live_a23.py arms_test.blend alien,skin
  R a3 live_a23.py arms_test.blend bones
  R a5 live_a5.py rigify_biped_light.blend
  R a6 live_a6.py mesh__biped_light.blend build
  R a8_1080 live_a8.py arms_test.blend 1080 1080
  R a8_1500 live_a8.py arms_test.blend 1500 1500
done
echo "ALL DONE $(date -Iseconds)" >> logs/final_progress.txt
