#!/bin/bash
# Last check after the final small edit (an operator only the tests used was removed from the add-on): headless set again, the new live tests and a few of round 4's on both backends.
cd "$RIG_WORK/7288_adjust_mode"
echo "start $(date -Iseconds)" > logs/last_progress.txt
bash run_all.sh > logs/last_run_all.txt 2>&1
echo "headless done $(date -Iseconds)" >> logs/last_progress.txt
for be in opengl vulkan; do
  powershell -NoProfile -File run_live_set.ps1 -Backend $be -Only l2,l3_light_front,l5,n2,n6,n7 > logs/last_live_set_$be.txt 2>&1
  for spec in "a4 live_a4.py mesh__biped_light.blend" "a1 live_a1.py Arms-v2.blend" "a2 live_a23.py Arms-v2.blend alien,skin" "a3 live_a23.py Arms-v2.blend bones" "a5 live_a5.py rigify_biped_light.blend" "a6 live_a6.py mesh__biped_light.blend build"; do
    set -- $spec
    rm -f "results/live/$1_$be.json"
    powershell -NoProfile -File run_one.ps1 -Backend $be -Script $2 -Tag $1 -Blend $3 -PreWrite ${4:+-Extra $4} > "logs/last_$1_$be.txt" 2>&1
  done
  echo "$be done $(date -Iseconds)" >> logs/last_progress.txt
done
echo "ALL DONE $(date -Iseconds)" >> logs/last_progress.txt
