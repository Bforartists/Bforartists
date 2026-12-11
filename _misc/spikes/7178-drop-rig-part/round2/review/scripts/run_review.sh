#!/bin/bash
# Re-runs every check of this review, headless, in order (about 6 minutes). Writes only inside review/.
cd "$(dirname "$0")/.."
R=./scripts/run.sh; S=../../../split; T=../blend/torso_socket.blend
mkdir -p results logs tmp
for s in biped_light biped_heavy body_female_stylized body_male_stylized; do
  $R bfa $S/rigs/rigify__$s.blend scripts/r0_refs.py "$(pwd)/tmp/refs_$s.json" > logs/r0_$s.log 2>&1
  $R bfa $S/meshes/mesh__$s.blend scripts/r1_tube.py $s > logs/r1_$s.log 2>&1
done
for s in biped_light biped_heavy; do $R bfa $S/meshes/mesh__$s.blend scripts/r1_tube.py $s float > logs/r1_${s}_float.log 2>&1; done
python scripts/s1_summary.py > logs/s1_summary.log
for s in biped_light body_female_stylized; do $R bfa $S/meshes/mesh__$s.blend scripts/r2_bent.py $s > logs/r2_bent_$s.log 2>&1; done
$R bfa $T scripts/r3_build.py socket front_ortho arm r3_socket_front_arm.blend > logs/r3_socket_front_arm.log 2>&1
./scripts/run_r3.sh
$R bfa $S/meshes/mesh__biped_light.blend scripts/r3_build.py parent_restore > logs/r3_parent_restore.log 2>&1
for f in r3_socket_front_arm r3_sculpt3k r3_bare2; do for p in blender bfa; do $R $p tmp/$f.blend scripts/r4_reopen.py r4_${f}_$p.json > logs/r4_${f}_$p.log 2>&1; done; done
L="$(pwd)/logs"
for spec in "light 0 mesh__biped_light" "heavy 0 mesh__biped_heavy" "apose 0 mesh__body_female_stylized" "sculpt 0 Arm-Sculpt-CC0" "light 1 torso_socket"; do
  set -- $spec; $R bfa ../blend/$3.blend scripts/r5_launch_headless.py $1 $2 "$L" r5_launch_$1_$2.json > logs/r5_launch_$1_$2.log 2>&1
done
$R bfa $T scripts/r6_ik_checks.py stand_left > logs/r6_stand_left.log 2>&1
for s in biped_light biped_heavy body_female_stylized body_male_stylized; do $R bfa $S/meshes/mesh__$s.blend scripts/r6_ik_checks.py build $s > logs/r6_build_$s.log 2>&1; done
$R bfa $T scripts/r7_module.py > logs/r7_module.log 2>&1
$R bfa ../blend/Arm-Sculpt-CC0.blend scripts/r8_sculpt.py > logs/r8_sculpt.log 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/r9_launcher_dryrun.ps1 > logs/r9_launcher.log 2>&1
$R bfa $T scripts/r10_fail_late.py > logs/r10_fail_late.log 2>&1
$R bfa ../blend/torso_socket.blend scripts/p0_undo_probe.py > logs/p0_undo_probe.log 2>&1
$R bfa $S/meshes/mesh__biped_heavy.blend scripts/d1_heavy_high.py > logs/d1_heavy_high.log 2>&1
python scripts/s2_trace.py > logs/s2_trace.log
./scripts/run_patched.sh > logs/run_patched.log 2>&1
RV_CODE="$(pwd)/code_patched" $R bfa $T scripts/r10_fail_late.py > logs/p_r10_fail_late.log 2>&1
echo "review checks done"
