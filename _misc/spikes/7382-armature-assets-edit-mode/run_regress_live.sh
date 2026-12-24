#!/bin/bash
# The live set of #7288 (round 4's set and the adjust-mode tests) on the code of #7324, one window after the other, for ONE backend. usage: run_regress_live.sh opengl|vulkan
W="$RIG_WORK/7382_asset_entry"
cd "$W"
be="$1"
mkdir -p results/live logs
P=logs/regress_live_progress.txt
powershell -NoProfile -File run_live_set.ps1 -Backend $be > logs/regress_live_set_$be.txt 2>&1
echo "round-4 live set $be done $(date -Iseconds)" >> $P
R() { tag="$1"; script="$2"; blend="$3"; extra="$4"; w="$5"; rm -f "results/live/${tag}_${be}.json"
      powershell -NoProfile -File run_one.ps1 -Backend $be -Script $script -Tag $tag -Blend $blend -PreWrite ${extra:+-Extra $extra} ${w:+-WinW $w} > "logs/regress_${tag}_${be}.txt" 2>&1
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
echo "regress live $be all done $(date -Iseconds)" >> $P
