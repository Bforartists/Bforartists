#!/bin/bash
# The whole set after the review fixes, one thing at a time: headless (round 4's set, the new tests, the second check's headless tests), then per backend: round 4's live set, the new live
# tests, the header width tests, the second check's live tests.
W="$RIG_WORK/7382_asset_entry"
cd "$W"
mkdir -p results/live logs rvfix/results/live
P=logs/fix_progress.txt
echo "start $(date -Iseconds)" > $P
bash run_all.sh > logs/fix_run_all.txt 2>&1
echo "round-4 headless done $(date -Iseconds)" >> $P
T="$W/tests"
run() { name="$1"; shift; bash "$W/run_bfa.sh" "$@" > "$W/logs/$name.log" 2>&1 || echo "FAILED $name" >> $P; }
run g1_guess "$W/blend/arms_test.blend" "$T/g1_guess.py"
run a1_robot_headless - "$T/a1_robot_headless.py"
run a1_adjust_headless - "$T/a1_adjust_headless.py"
run g2_guards - "$T/g2_guards.py"
for m in bones optin; do run a5_foreign_$m "$W/blend/rigify_biped_light.blend" "$T/a5_foreign_headless.py" $m; done
for s in alien bones; do for m in heat none envelope; do run a23_${s}_$m - "$T/a23_headless.py" $s $m; done; done
for s in light female; do for k in on off; do run a6_rig_${s}_$k - "$T/a6_rig_headless.py" $s $k; done; done
bash rvfix/run_all_h.sh > logs/fix_rvh.txt 2>&1
echo "new headless done $(date -Iseconds)" >> $P
for be in opengl vulkan; do
  powershell -NoProfile -File run_live_set.ps1 -Backend $be > logs/fix_live_set_$be.txt 2>&1
  echo "round-4 live set $be done $(date -Iseconds)" >> $P
  R() { tag="$1"; script="$2"; blend="$3"; extra="$4"; w="$5"; rm -f "results/live/${tag}_${be}.json"
        powershell -NoProfile -File run_one.ps1 -Backend $be -Script $script -Tag $tag -Blend $blend -PreWrite ${extra:+-Extra $extra} ${w:+-WinW $w} > "logs/fix_${tag}_${be}.txt" 2>&1
        echo "$tag $be $(date -Iseconds)" >> $P; }
  R a4 live_a4.py mesh__biped_light.blend
  R a4b live_a4b.py mesh__biped_light.blend
  R a9 live_a9.py mesh__biped_light.blend
  R a1 live_a1.py arms_test.blend
  R a10 live_a10.py arms_test.blend
  R a2 live_a23.py arms_test.blend alien,skin
  R a3 live_a23.py arms_test.blend bones
  R a5 live_a5.py rigify_biped_light.blend
  R a6 live_a6.py mesh__biped_light.blend build
  R a8_1080 live_a8.py arms_test.blend 1080 1080
  R a8_1500 live_a8.py arms_test.blend 1500 1500
  R hdr_w1247 live_hdr.py five_parts_light.blend w1247 1500
  R hdr_w897 live_hdr.py five_parts_light.blend w897 1080
  R hdr_w700 live_hdr.py five_parts_light.blend w700,0.646
  R hdr_w538 live_hdr.py five_parts_light.blend w538,0.497
  RV() { tag="$1"; script="$2"; blend="$3"; extra="$4"; rm -f "rvfix/results/live/${tag}_${be}.json"
         powershell -NoProfile -File rvfix/rv_live.ps1 -Backend $be -Script $script -Tag $tag -Blend "$W/blend/$blend" ${extra:+-Extra $extra} > "logs/fix_rv_${tag}_${be}.txt" 2>&1
         echo "rv $tag $be $(date -Iseconds)" >> $P; }
  RV nav lv_nav.py arms_test.blend
  RV header lv_header.py five_parts_light.blend
  RV offer lv_offer.py mesh__biped_light.blend
  RV guess lv_guess.py arms_test.blend
  RV regress_light lv_regress.py mesh__biped_light.blend light
  RV regress_stand lv_regress.py torso_socket.blend stand
  RV regress_sculpt lv_regress.py Arm-Sculpt-CC0.blend sculpt
done
echo "ALL DONE $(date -Iseconds)" >> $P
