#!/bin/bash
# The live set of #7324 for ONE backend, one window after the other (each its own process, self-quitting, watchdog on its PID in run_live.ps1).
# usage: run_p_set.sh opengl|vulkan [tag,tag,...]      tags: p1 p2 p3 p4 p5 p6 p7 p8 p9a p9b p10 p12w p12n p13 fix1 fix2a fix2b dog
W="$RIG_WORK/7382_asset_entry"
cd "$W"
be="$1"; only="$2"
R() { tag="$1"; script="$2"; blend="$3"; extra="$4"; wd="$5"
  if [ -n "$only" ] && [[ ",$only," != *",$tag,"* ]]; then return; fi
  rm -f "results/live/${tag}_${be}.json"
  bash live.sh "$be" "$script" "$tag" "$blend" "${extra:-x}" "${wd:-1300}" > "logs/_live_${tag}_${be}.txt" 2>&1
  ok=$(python -c "import json;print(json.load(open('results/live/${tag}_${be}.json'))['all_ok'])" 2>/dev/null || echo missing)
  echo "$tag $be all_ok=$ok $(date -Iseconds)" >> "logs/p_set_${be}.txt"
}
R p1 live_p1.py test_part_arm.blend
R p2 live_p2.py two_meshes.blend
R p3 live_p3.py two_meshes.blend
R p4 live_p4.py test_part_arm.blend
R p5 live_p5.py two_meshes.blend
R p6 live_p6.py mesh__biped_light.blend
R p7 live_p78.py two_meshes.blend p7
R p8 live_p78.py two_meshes.blend p8
R p9a live_p9.py test_part_arm.blend a
R p9b live_p9.py mesh__biped_light.blend b
R p10 live_p10.py test_part_arm.blend
R p12w live_p12.py test_part_arm.blend wide 1495
R p12n live_p12.py test_part_arm.blend narrow 1300
R p13 live_p13.py two_meshes.blend
R fix1 live_fix1.py test_part_arm.blend
R fix2a live_fix2.py two_meshes.blend a
R fix2b live_fix2.py test_part_leg_rigify.blend b
R dog live_dog.py rv_live_dog.blend 99
echo "set done $be $(date -Iseconds)" >> "logs/p_set_${be}.txt"
