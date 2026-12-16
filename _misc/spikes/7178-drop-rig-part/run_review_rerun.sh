#!/bin/bash
# Runs the independent review's scripts (review/scripts, read-only) against the final code. Settings, temp, results and logs stay in THIS folder.
W="$RIG_WORK/7178_drop_part"
S="$W/review/scripts"; O="$W/results/review_rerun"; L="$W/logs/review_rerun"
export BLENDER_USER_RESOURCES="$W/userres" TEMP="$W/tmp" TMP="$W/tmp" PYTHONDONTWRITEBYTECODE=1
EXE="$BFORARTISTS"
M="$RIG_TESTFILES/meshes"
run() { local b="$1" s="$2" name="$3"; shift 3
  if [ "$b" = "-" ]; then "$EXE" -b -Y --factory-startup --python-exit-code 1 --python "$S/$s" -- "$@" > "$L/$name.log" 2>&1 || echo "FAILED $name"
  else "$EXE" -b -Y --factory-startup "$b" --python-exit-code 1 --python "$S/$s" -- "$@" > "$L/$name.log" 2>&1 || echo "FAILED $name"; fi; }
for s in light heavy; do run "$M/mesh__biped_$s.blend" r1_placement.py r1_$s $s "$O/r1_$s.json"; done
for b in body_male_realistic body_male_stylized body_female_realistic body_female_stylized; do run "$M/mesh__$b.blend" r1b_other_bodies.py r1b_$b $b "$O/r1b_$b.json"; done
for w in lo hi; do run "$W/blend/Arm-Sculpt-CC0.blend" r2_sculpt.py r2_sculpt_$w $w "$O/r2_sculpt_$w.json"; done
run "$M/mesh__biped_light.blend" r3_module.py r3_module "$W/code" "$O/r3_module_final.json"
run "$M/mesh__biped_light.blend" r3b_nonmesh.py r3b_nonmesh "$O/r3b_nonmesh_final.json" "$W/code"
run "$M/mesh__biped_light.blend" r3c_modal_paths.py r3c_modal_paths "$W/code" "$O/r3c_modal_paths_final.json"
run "$M/mesh__biped_light.blend" r4_socket.py r4_socket "$O/r4_socket_final.json"
run "$M/mesh__biped_light.blend" r6_ortho_origin.py r6_ortho_origin "$O/r6_ortho_origin_final.json" "$W/code"
run "$M/mesh__biped_light.blend" r7_region_lookup.py r7_region_lookup "$W/code" "$O/r7_region_lookup_final.json"
echo "review rerun done"
