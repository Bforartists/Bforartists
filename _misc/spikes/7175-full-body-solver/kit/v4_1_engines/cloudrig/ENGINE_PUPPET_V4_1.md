# Puppet kit 4.1 on the CloudRig light biped

8 December 2026. Rig: `cloudrig__biped_light.blend` (CloudRig 2.2.34, armature `CLOUD RIG BIPED Light`, mesh `CLD BIPED Light`, height 1788 mm, 29 deform bones). Build 5.4.0 Alpha, headless `-b --factory-startup -t 1`, fresh user-resources folder per run, no autoexec, add-on not loaded, scripts in the file not run. Every run opened a copy of the rig (`rig/rig_copy.blend`) and never saved it.

All paths below are relative to the folder `v4_1_engines/cloudrig/`. The kit code was used as found: `FREEZE.txt` of the 4.1 code and of the v3 code were both checked, every line OK (`logs/freeze_check_v4_1.txt`, `logs/freeze_check_v3.txt`). No `Traceback` in any log (grep over `logs/` and `kit_*/logs/`). Nothing was fixed in the kit.

Words used: "touch" = press and release with no mouse movement. "Mesh mm" = largest vertex move of the evaluated mesh. "Drag miss" = distance of the dragged joint on the rig from where the drag asked for it. "Pinned part moved" = largest move of any joint of a pinned part (foot, toe) on the rig. "Stored IK spine state" = the file as stored, `Spine_ik` = 1, where the spine is driven by IK and FK-Spine / FK-Chest are overridden by a constraint. "FK spine state" = `Spine_ik` = 0.

## 1. How the numbers were made

- Maps (section 2) in `maps/`. Check outputs in `results/check_<v3|v4_1>_<map>/`.
- The whole 4.1 kit (`run_kit.sh`, 22 steps) on three maps: `kit_v4_1_T/`, `kit_v4_1_LIKO/`, `kit_v4_1_LIKOR/`. The whole v3 kit on the maps T and LIKO: `kit_v3_T/`, `kit_v3_LIKO/` (logs `logs/kit_*.log`, lane files `logs/lane_A.txt`, `lane_B.txt`). The v3 kit has fewer touch/pinned starts (144 or 151) than the 4.1 kit (275 or 277), so for touch and pinned the like-for-like v3 number comes from the 4.1 `rig_tests.py` run with the v3 puppet (`PUPPET_CODE`), same starts: `results/rt_v3_<map>_touch`, `rt_v3_<map>_pinned`. The v3 kit's own numbers are also given where they match the earlier tester's table (they do: touch 112.25 mm, hand miss median 18.31 mm, rig drift 1393.0 / 355.1 mm, memory 198.04 mm).
- Own probe scripts (`scripts/`, adapted from the earlier review's probe scripts `e2_eval`, `e3_misc`, `e5_keep`; new: `d_drags.py`, `micro.py`, `make_rt_cr.py`, `summarize.py`, `make_table.py`, `drag_stats.py`, `cmp_*.py`). They import the kit's `puppet.py` as the thing under test and measure on the rig itself (deform bone heads and tails, evaluated mesh). Each is run with the v3 code and the 4.1 code (`runp.sh`).
- `scripts/rig_tests_cr.py` is a copy of the frozen 4.1 `rig_tests.py` with three marked patches (`PATCH 1..3`, made by `make_rt_cr.py`), needed only because the kit's `touchkeys`, `dragkeys`, `repeat` look for a quaternion control named `upper_arm_fk.L` and CloudRig has none (all its controls are Euler). The patch picks `FK-UpperArm.L` and sets its rotation mode to quaternion or axis-angle for those cases. The code under test (`puppet.py`, solver) is not patched. Run as `scripts/runrt.sh`.
- All v3 numbers in the table were measured in this run. None is copied from the old review; where the old review's number is the same, it is said so.
- Big caution on "touch": in 4.1 a touch writes nothing (a rule of the kit), so every touch row is 0.00 by construction in 4.1. A zero there shows only that nothing is written. It does not show that a write would be right. So I added `scripts/micro.py`: from each start every joint is dragged 2 mm and the mesh change is measured. A clean 2 mm drag moves the mesh about 4 to 7 mm (shoulder lever, measured at rest: 4.7 mm). Anything above 10 mm is damage from writing.
- Result index with every table value and its files: `results/CASE_TABLE.json` (text: `results/CASE_TABLE.txt`), `results/SUMMARY.json`, `results/DRAG_STATS.json`.

## 2. Maps

| name | file | what it is |
|---|---|---|
| T | `maps/cloudrig__biped_light__T.json` | the earlier tester's map, unchanged: spine1 FK-Spine gain 2.0, spine2 FK-Chest gain 2.0, no spine IK target |
| LIKO | `maps/cloudrig__biped_light__LIKO.json` | the earlier review's best map, unchanged: spine2 written by FK-Spine gain 1.0, the spine limb has the IK target CHST-Spine on spine2, limb/neck/head joints named on the ORG bones as `bone` |
| LIKOR | `maps/cloudrig__biped_light__LIKOR.json` | honest LIKO: the 23 joints that LIKO put on an ORG bone keep the deform bone as `bone` and name the ORG bone in `read` (made by `scripts/make_maps.py`) |

Check results (`results/check_*`, notes in `maps/map_notes.txt`):

| map | v3 check | 4.1 check |
|---|---|---|
| T | 6 problems (3 single-control rows, FK fit 100.2 mm, "FK-Shoulder.R is 61.2 mm from where it was written (a constraint overrides it)", IK fit 100.2 mm) | 5 problems (3 single-control rows 27.0, 27.0, 18.9 mm; FK fit 6.34 mm; IK fit 13.63 mm). The "constraint overrides it" line is gone. |
| LIKO | 23 problems, stops: ORG bones are "not a deform bone" | the same 23 problems, stops. The message now says a `read` bone would be allowed. LIKO as written cannot pass the 4.1 check either. |
| LIKOR | 3 problems (v3 ignores `read`, so the joints read the deform bones) | 4 problems, check runs to the end, no non-deform complaint: hips and spine2 single-control rows (37.4 mm each: the control turns more than one joint), FK fit reach 6.33 mm, and toe_L hinge axis 2.29 deg off (tolerance 2.0) |

So the honest version passes the check without a workaround for the "not a deform bone" problem, but not with zero problems. The two single-control rows and the 6.3 mm fit are the spine facts (one control turns two joints; two Stretch-To spine bones). The toe_L finding is new: with the deform bone the check reports 0.0 deg for toe_L (the roll axis of a Stretch-To bone has no meaning), and read from the ORG bone it finds the real 2.29 deg. I did not correct it (no map was corrected after its first check; the task asked for these three maps).

`read` works on this rig: rest vs deform 0.0009 mm (LIKOR) against 0.0026 mm (T). Twist (control rolled 30 deg and elbow or knee bent 60 deg, read error of the puppet against the rig joints, `results/e3_*`): arm 137.0 mm (T, and v3 on LIKOR) -> 0.003 mm (LIKOR 4.1); leg 245.3 mm -> 0.003 mm. Kit FK fit, `twist 0.50`, upper arm angle error 8.19 deg (T) -> below 0.5 deg, not listed (LIKOR) (`kit_v4_1_T/results/t1_t2_fit_shift_mesh.json` and `kit_v4_1_LIKOR/...`). Hand drag from that twisted and bent start: miss 0.94 mm (T, 4.1) against 0.60 mm (LIKOR); foot 4.70 mm against 0.16 mm.

## 3. Summary table (v3 -> v4.1)

Values are "v3 | v4.1". Files are folders under `results/` unless marked `kit_...`. Map names as above. Starts named in quotes are the starts of `scripts/d_drags.py` and `scripts/micro.py` (built from this rig's controls by name).

### 3a. The gain defect (gain 2 on the spine controls), map T

| case | v3 | v4.1 | files |
|---|---|---|---|
| FK spine state, FK fit by drag, joint max, reach 0.25 / 0.5 / 1.0 (mm) | 56.98 / 100.20 / 139.23 | 2.24 / 6.34 / 10.23 | `e2fk_v3_T`, `e2fk_v4_1_T` |
| same, twist 0.5 | 38.57 | 4.71 | same |
| kit check, FK fit reach (mm) | 100.20 | 6.34 | `check_v3_T`, `check_v4_1_T` |
| arms and legs IK, spine FK, fit joint max, reach 0.25 / 0.5 / 1.0 (mm) | 56.97 / 100.19 / 139.23 | 4.33 / 13.62 / 27.47 | `e2ik_v3_T`, `e2ik_v4_1_T` |
| same on LIKOR (for scale) | 0.76 / 2.16 / 3.48 | 0.76 / 2.16 / 3.48 | `e2ik_*_LIKOR` |
| touch, FK spine controls turned 30 deg, worst start (mm) | 102.99 (FK-Spine Z) | 0.00 (nothing written) | `e2fk_*_T`, `kit_v4_1_T` |
| 2 mm drag, worst of 23 starts with the spine in FK (mm) | 541.39 (body turned 90) | 6.74 | `mi_v3_T`, `mi_v4_1_T` |
| real hand drag from plain rest, FK spine state, drag miss (mm) | 20.61 | 0.25 | `dd_v3_T`, `dd_v4_1_T` |
| real hand drag, spine twisted: FK-Spine Z 30 / FK-Chest Y 30 / HipsLower-Spine X 30 (mm) | 108.61 / 61.74 / 52.56 | 4.08 / 12.70 / 1.91 | same |
| real hand drag, combined FK spine pose (mm) | 38.28 | 5.47 | same |
| kit hand drags, median miss over 275 starts (mm) | 20.61 | 0.25 | `rt_v3_T_pinned`, `kit_v4_1_T` |
| **stored IK spine state**, real hand drag from plain rest (mm) | 7.87 | **85.93** | `dd_*_T` |
| stored IK spine: CHST-Spine X 30 / Y 30 / Z 30 (mm) | 8.89 / 55.53 / 0.02 | **105.38 / 195.27 / 14.13** | same |
| stored IK spine: HIP-Spine X 20 / combined IK-spine pose (mm) | 7.65 / 17.22 | **333.39 / 287.45** | same |
| stored IK spine, 2 mm drag from every joint, rest start (mm) | 3.79 | **255.88** | `mi_*_T` |
| stored IK spine, 2 mm drag, worst of 6 starts (mm) | 95.40 | **392.66** | same |
| stored IK spine, kit follow-slider rows, hand drag miss (mm) | 14.30 / 23.95 | **54.46 / 43.85** | `e3_*_T` (`follow`) |

Reading: in the FK spine state the gain defect is gone (the tool-path fit at reach 0.5 is the same 6.3 mm that a gain-1 map with the right control gives). In the stored IK spine state, where a constraint overrides the gained control, 4.1 is much worse than v3. Cause: not isolated here. It is consistent with the earlier review's finding that a gained control that a constraint overrides is predicted wrongly once the gain is applied.

### 3b. Body control turned, location moved

| case | map | v3 | v4.1 | files |
|---|---|---|---|---|
| touch after the body control (`TORSO-Spine`) turned 30 / 90 / 15 about X deg: mesh mm; control angle left after the touch | T | 143.66 / 540.85 / 46.67; control reset to 0 | 0.00; control keeps 30 / 90 / 15 | `e3_v3_T`, `e3_v4_1_T` |
| same | LIKOR | 65.43 / 182.31 / 32.96; control reset to 0 | 0.00; keeps 30 / 90 / 15 | `e3_*_LIKOR` |
| 2 mm drag after the body control turned 30 / 90 deg about Z (mm) | T | 144.35 / 541.39 | 4.82 / 4.86 | `mi_*_T` |
| same | LIKOR | 65.78 / 182.51 | 4.83 / 4.86 | `mi_*_LIKOR` |
| real hand drag after 30 / 90 deg turn (mm) | T | 147.82 / 534.19 | 0.23 / 0.22 | `dd_*_T` |
| same | LIKOR | 64.95 / 177.05 | 0.23 / 0.22 | `dd_*_LIKOR` |
| real chest drag after 30 / 90 deg turn (mm) | LIKOR | 65.85 / 180.67 | 9.11 / 9.27 | same |
| kit touch group `body_turn` (8 starts): worst mesh mm; control turn deg | T / LIKO | 540.85; 180.0 / 185.00; 90.0 | 0.00; 0.0 | `rt_v3_*_touch`, `kit_v4_1_*` |
| touch after a written control's location moved 30 to 50 mm (kit group `fk_loc`, 21 starts): worst mesh mm; control moved mm | T / LIKO | 53.55; 50.0 / 53.28; 50.0 | 0.00; 0.0 | same |
| 2 mm drag, FK-UpperArm.R 30 mm up / FK-Thigh.L 40 mm fwd / FK-Spine 50 mm side (mm) | T | 31.17 / 40.89 / 34.93 | 4.74 / 4.74 / 4.87 | `mi_*_T` |
| same | LIKOR | 31.10 / 40.89 / 50.61 | 4.81 / 4.81 / 4.88 | `mi_*_LIKOR` |
| kit pinned, group `fk_loc`: pinned part moved mm / drag miss mm | T / LIKO | 50.0 / 51.2, 50.0 / 49.9 | 16.2 / 5.1 (both maps) | same |
| real hand drag with FK-UpperArm.R 40 mm up (mm) | LIKOR | 40.14 | 1.38 | `dd_*_LIKOR` |
| real foot drag with FK-Thigh.L 40 mm forward: miss mm | T | 39.97 | 0.59 | `dd_*_T` |

The location test was not run on this rig in v3 before; the v3 column here is new. One thing in the fix is not complete: a hips drag from a start where a leg control sits 30 to 50 mm off still moves the pinned foot 16.2 mm in 4.1 (`FK-Knee.R` up 40 mm; `FK-Foot.L` forward 30 mm: 12.6 mm).

### 3c. Keys past 180 degrees

Euler is the native mode on this rig. Quaternion and axis-angle were made by switching `FK-UpperArm.L` (`scripts/rig_tests_cr.py`, 36 cases per map: 3 modes x 3 interpolations x 4 frames, at keys 9 and 25 and between keys 13 and 21, 8 grabs each, all frames 1 to 37 compared).

| case | map | v3 | v4.1 | files |
|---|---|---|---|---|
| Euler (control FK-Shoulder.L), touch at a key / between keys: mesh mm over frames 1..37 | T | 1749.21 / 1749.22 | 0.00 / 0.00 | `rt_v3_T_touchkeys_cr`, `rt_v4_1_T_touchkeys_cr` |
| Quaternion, at a key / between keys | T | 0.01 / 279.53 | 0.00 / 0.00 | same |
| Axis-angle, at a key / between keys | T | 1204.03 / 1394.22 | 0.00 / 0.00 | same |
| same, all three modes | LIKOR | 1749.21 / 0.01 / 1204.04 at keys; between keys 1749.21 / 279.53 / 1168.41 | 0.00 everywhere | `rt_*_LIKOR_touchkeys_cr` |
| keys added by one touch (largest of 36 cases) | T | 199 | 0 | same |
| real hand drag with keying: largest turn of a control between neighbouring frames, before -> after (Euler / quat / axis-angle, deg) | T | 20.5 -> 143.8 / 64.9 -> 64.9 / 20.5 -> 177.7 | 20.5 -> 20.5 / 64.9 -> 64.9 / 20.5 -> 20.5 | `rt_*_T_dragkeys_cr` |
| same | LIKOR | 20.5 -> 143.8 / 64.9 -> 64.9 / 20.5 -> 169.8 | 20.5 -> 20.5 / 64.9 -> 64.9 / 20.5 -> 20.5 | `rt_*_LIKOR_dragkeys_cr` |
| same drags, largest mesh change outside the two keys next to the drag frame (mm, worst of 24) | T / LIKOR | 599.97 / 605.50 | 56.46 / 56.50 | same |
| 50 touches through the remembered pose, worst mesh mm after 50 (Euler / quat / axis / quat linear / static) | T | 1748.82 / 279.55 / 1087.31 / 227.58 / 72.93 | 0 / 0 / 0 / 0 / 0 | `rt_*_T_repeat_cr` |
| Euler `FK-Hand.R` keyed 170 to 230 deg, touch at frame 11, key step: value at frame 11 after; worst mesh mm over frames 3..19 | T, LIKOR | 200 rewritten as -160; 401.2 | stays 200; 0.0 | `e3_*` (`euler`) |
| same keyed case, 2 mm drag then key step: worst mesh mm over frames 3..19 | T, LIKO, LIKOR | 401.8 | 2.2 (the drag itself) | `mi_*` (`microkey`) |
| kit touch group `keyed_past180` (44 starts): worst mesh mm; sweep over frames 1..21 | T / LIKO | 818.41; 2248.5 / 269.60; 2248.5 | 0.00; 0.00 | `rt_v3_*_touch`, `kit_v4_1_*` |

What the 56 mm is: in `dragkeys` only one control carries a curve; after a real drag the tool keys the controls it wrote at the drag frame, and frames outside the neighbouring keys change. I did not isolate it. Quaternion rows are the same before and after (64.9 deg is the keyed curve itself, as on Rigify).

### 3d. Pinned parts, hand and hips drags, kit starts (275 starts for T, 277 for LIKO and LIKOR; hand and hips drag from each)

| case | map | v3 puppet | 4.1 | files |
|---|---|---|---|---|
| hand drags: pinned part moved max mm; rows over 1 mm | T | 50.00; 8 | 0.29; 0 | `rt_v3_T_pinned`, `kit_v4_1_T/results/pinned_rig_pinned.json` |
| same | LIKO | 50.00; 8 | 0.29; 0 | `rt_v3_LIKO_pinned`, `kit_v4_1_LIKO` |
| hand drags: miss median / max mm | T | 20.61 / 632.3 | 0.25 / 194.6 | same |
| same | LIKO | 0.25 / 246.4 | 0.25 / 194.6 | same |
| hips drags: pinned part moved max mm; rows over 1 mm | T | 372.74; 40 | 372.75; 34 | same |
| same | LIKO | 372.74; 39 | 372.74; 35 | same |
| hips drags: miss median / max mm | T and LIKO | 1.33 / 88.8 | 1.33 / 88.8 | same |
| kit v3 own run (144 / 151 starts, the earlier tester's numbers): hand miss median / max; hips pinned moved max | T | 18.31 / 108.6; 88.0 | not comparable (other starts) | `kit_v3_T` |
| same | LIKO | 0.25 / 19.8; 88.0 | not comparable | `kit_v3_LIKO` |
| IK goal beyond the Limit Distance: hips drag 0.05 H, IK-Foot.L target 0.08 H too low, pinned foot moved mm (the rig alone, body lowered the same amount: 89.4) | T, LIKOR | 87.99 | 87.99 | `e3_*` (`reach`) |
| same with 0.04 H (rig alone 70.5) | T, LIKOR | 70.54 | 70.54 | same |
| same with `ik_stretch_left_leg` 1 | T, LIKOR | 0.00 | 0.00 | same |
| kit pinned, hips-drag rows over 1 mm by group (T, 4.1): ik_target_move 10, keyed_past180 8, scale_length 5, hyperext 4, fk_loc 2, combined 2, keyed 2, body_turn 1 | T | not counted by group | see left | `kit_v4_1_T` |

The 372.74 mm (hips drag, a knee control keyed to 200 deg) and the clamp starts are the puppet's joint limits: the read is clamped (`limit_clamp_deg` 154.5 deg for those two rows). Not changed by 4.1, as announced. The 88.0 mm is the rig itself (the Limit Distance keeps the foot on a sphere; lowering the body moves the sphere), not a write defect: the writer moved the IK target 0.004 mm.

### 3e. Fit, drift, hold

| case | map | v3 | v4.1 | files |
|---|---|---|---|---|
| kit FK fit joint max, reach 0.25 / 0.5 / 1.0, crouch 0.5, twist 0.5 (mm) | T | 56.98 / 100.20 / 139.23 / 0.007 / 38.57 | 2.24 / 6.34 / 10.23 / 0.014 / 4.71 | `kit_v3_T`, `kit_v4_1_T` (`t1_t2_fit_shift_mesh.json`) |
| same | LIKO | 2.24 / 6.33 / 10.23 / 0.004 / 4.71 | 2.24 / 6.33 / 10.23 / 0.014 / 4.71 | `kit_v3_LIKO`, `kit_v4_1_LIKO` |
| kit IK fit as found, same poses (mm) | T | 56.98 / 100.20 / 139.23 / 0.05 / 38.57 | 4.33 / 13.62 / 27.48 / 0.05 / 13.99 | same |
| same | LIKO and LIKOR | 0.76 / 2.16 / 3.49 / 0.05 / 1.62 | 0.76 / 2.16 / 3.49 / 0.05 / 1.62 | same |
| drift through the rig, 200 cycles, remembered pose: hand / foot (mm) | T | 50.0 / 91.3 | 62.4 / 16.1 | `kit_*_T/results/rigdrift_rig_rigdrift.json` |
| same, re-read pose: hand / foot (mm) | T | 1393.0 / 355.1 | 272.5 / 50.0 | same |
| drift through the rig, remembered / re-read: hand / foot | LIKO | 105.7 / 16.1; 220.9 / 16.1 | 105.7 / 16.1; 220.7 / 16.1 | `kit_*_LIKO` |
| same | LIKOR (4.1 only) | not run | 105.7 / 16.1; 220.7 / 16.1 | `kit_v4_1_LIKOR` |
| foot hold slip: FK / FK retimed / FK keys by the puppet / IK as found (mm) | T | 19.04 / 19.11 / 0.052 / 0.005 | 19.04 / 19.11 / 0.052 / 0.005 | `t4_foot_hold.json` of both kits |
| same | LIKO | 19.04 / 19.11 / 0.005 / 0.005 | 19.04 / 19.11 / 0.018 / 0.005 | same |
| memory (kit): worst rig move mm; edits that still used the remembered pose | T | 198.04; 2 of 9 | 0.00; 2 of 9 | `memory_rig_memory.json` |
| same | LIKO | 0.00; 1 of 8 | 0.00; 1 of 8 | same |
| keep, Euler FK keys, drag at frame 11: all joints at frames 11 / 5 / 16 (mm); pinned limb joints | T | 134.1 / 83.9 / 40.4; 0.99 / 0.38 / 0.44 | 106.8 / 51.1 / 44.5; 0.99 / 0.38 / 0.44 | `keep_rig_keep.json` |
| same | LIKO | 106.0 / 29.6 / 63.7 | 106.0 / 29.6 / 63.7 | same |
| keep, own script: rig against puppet after release; hand miss at frame 11 (mm) | T | 51.8; 48.6 | 5.9; 2.3 | `e5_v3_T`, `e5_v4_1_T` |
| puppet-only drift (`drift_drift_*`, `drift_rig_drift`), magnet, quality, stretch, heavy cost | T, LIKO | identical leaf by leaf (0 differing numbers) | | `results/KIT_COMPARE_V3_V41_T.json`, `results/KIT_COMPARE_V3_V41_LIKO.json` |

The one-line reading of the drift rows: the 1393 mm of the tester map falls to 272.5 mm in 4.1 on the same map. Map LIKO is at 220.7 mm in both versions, so the remaining drift is the solver and the spine, not the write.

## 4. D. Real drags from hand-made starts (hand, hips, chest, foot)

25 starts per map (`scripts/d_drags.py`), four drags from each, 20 moves per drag. Hand 0.06 H forward, hips 0.05 H down, chest (0.05 forward, 0.02 down) H, foot (0.06 forward, 0.02 up) H, H = 1788 mm. Feet pinned (the other foot for the foot drag). Miss and pinned part moved in mm. Per-start rows: `results/dd_<v3|v4_1>_<map>/d_drags_*.json`; statistics: `results/DRAG_STATS.json`; cases: `results/CASE_TABLE.txt`.

| role | map | miss median v3 -> 4.1 | miss max v3 -> 4.1 | miss max, starts with the spine in stored IK state, v3 -> 4.1 | pinned part moved, max, v3 -> 4.1 |
|---|---|---|---|---|---|
| hand | T | 36.60 -> 1.91 | 534.19 -> 333.39 | 55.53 -> **333.39** | 40.00 -> 0.05 |
| hand | LIKOR | 1.43 -> 0.88 | 177.05 -> 12.74 | 12.28 -> 12.28 | 40.00 -> 0.04 |
| hips | T and LIKOR | 1.33 -> 1.33 | 3.77 -> 3.77 | 1.47 -> 1.47 | 87.99 -> 87.99 (IK target beyond reach) |
| chest | T | 9.18 -> 9.18 | 252.36 -> 21.52 | 9.42 -> 9.42 | 40.00 -> 28.68 |
| chest | LIKOR | 9.17 -> 9.17 | 180.67 -> 21.50 | 9.35 -> 9.35 | 40.00 -> 28.68 |
| foot | T and LIKOR | 0.59 -> 0.59 | 39.97 -> 33.85 | 17.25 -> 17.25 | 0.02 -> 0.01 |

Where the big ones come from: hand on T, 4.1: the five stored-IK-spine starts above 20 mm (rest 85.9, CHST-Spine X 30 105.4, Y 30 195.3, HIP-Spine X 20 333.4, combined 287.4 mm; the gain case, section 3a). Hand on LIKOR, 4.1: the largest are FK-Spine Y 30 and FK-Chest Y 30 (12.74 and 12.70 mm: spine twist about its own axis is not visible on the Stretch-To spine bones, so the puppet cannot read it) and CHST-Spine Y 30 (12.28 mm). Chest drag: the puppet itself misses by 9.1 mm at rest (puppet miss 9.12 mm), so 9.2 mm is the solver, not the write. Foot drag, 33.85 mm: the start with the IK foot target 0.08 H below reach; the foot drag asks the rig for a position the IK cannot give (inferred from the same start's 142 mm target-to-foot gap in `e3_*` `reach`). Pinned part moved 28.68 mm on the chest drag and 87.99 mm on the hips drag: the same beyond-reach start. Everything else, on every role and map in 4.1, moves a pinned part by 0.05 mm or less, except the hips drags listed in 3d.

Hand and hips drags by start (examples, map LIKOR, v3 -> 4.1, miss / pinned moved): rest FK hand 0.25 / 0.00 -> 0.25 / 0.00; stored IK rest hand 0.03 -> 0.03; hips 1.33 -> 1.33 in both; "TORSO-Spine Z 90" hand 177.05 -> 0.22; "FK-Thigh.L moved 40 mm fwd" hand 0.25 / 40.00 -> 0.25 / 0.00 and hips 1.33 / 40.00 -> 1.33 / 0.01 (the pinned foot no longer moves).

Kit hand and hips drags on the kit's own starts (3d) agree: hand miss median 0.25 mm, hips 1.33 mm.

## 5. What is fixed on this rig (measured, 4.1 against v3)

1. Gain defect in the FK spine state, map T: FK fit 100.20 -> 6.34 mm, hand drag from rest 20.61 -> 0.25 mm, drift through the rig re-read 1393.0 -> 272.5 mm hand and 355.1 -> 50.0 mm foot, memory 198.04 -> 0.00 mm, touch and 2 mm drag after any spine control turn 103 mm -> 0.00 and 6.74 mm.
2. Body control rotation reset: touch 143.66 / 540.85 mm (T) and 65.43 / 182.31 mm (LIKOR) after a 30 / 90 deg turn -> 0.00 mm, the control keeps 30 / 90 deg; a 2 mm drag after the turn 144 / 541 mm -> 4.8 mm; real hand drag 147.82 / 534.19 -> 0.23 / 0.22 mm.
3. Location of FK controls (30 to 50 mm): touch 53.5 mm -> 0.00, 2 mm drag 31 to 51 mm -> 4.7 to 4.9 mm, foot drag 39.97 -> 0.59 mm, pinned foot on a hips drag 50.0 -> 16.2 mm (partly).
4. Keys past 180 deg, Euler, quaternion and axis-angle: all 36 touch cases per map, all frames 1 to 37, at keys and between keys, from up to 1749 mm to 0.00 mm; no keys or curves added by a touch (199 -> 0); a real drag no longer spins any control between frames (Euler 143.8 -> 20.5 deg, axis-angle 177.7 -> 20.5 deg); the `FK-Hand.R` 200 deg value stays 200 deg (v3 wrote -160 deg, 401 mm).
5. Pinned feet on hand drags: 50.0 mm -> 0.29 mm worst over 275 kit starts (T); 0 rows over 1 mm (8 in v3).
6. The `read` field: the ORG bones remove the twist loss (137.0 / 245.3 mm read error -> 0.003 mm; upper arm angle error 8.19 deg -> below 0.5 deg).
7. Kit touch, 275 starts (T) or 277 (LIKO): worst 818.41 / 269.60 mm -> 0.03 mm, starts over 1 mm 54 / 30 -> 0.

## 6. What is not fixed

1. The IK goal beyond reach: hips drag moves the pinned foot 87.99 mm in v3 and 4.1 (rig alone 89.4 mm). With IK stretch on: 0.00 mm. The tool does not change the user's IK target, and does not detect the gap.
2. The puppet's joint limits clamp a read: hips drag pinned part moved 372.74 mm unchanged (34 of 275 hips rows over 1 mm in 4.1, 40 in v3), hand drag miss max 194.6 mm (a shoulder control keyed to 200 deg).
3. The gain on a spine control that a constraint overrides (stored IK spine state): worse, see section 7. Only map LIKO and LIKOR avoid it.
4. FK fit of the two Stretch-To spine bones: 6.33 mm at reach 0.5 on every map that writes FK-Spine on spine2 (T and LIKOR), unchanged between v3 and 4.1 on LIKOR.
5. Spine twist about its own axis: hand drag miss 12.7 mm on LIKOR with FK-Spine or FK-Chest turned 30 deg about Y.
6. Drift through the rig: 105.7 mm (hand, remembered) and 220.7 mm (hand, re-read) on LIKOR in both versions.
7. Foot hold in FK keys: slip 19.04 mm in both (the puppet's own keys hold it to 0.018 mm).
8. A hips drag from a start with a leg control 30 to 50 mm off still moves the pinned foot 12.6 to 16.2 mm in 4.1.
9. Chest drag misses its target by 9.2 mm at rest (the solver).

## 7. What got worse in 4.1 on this rig

1. Map T, stored IK spine state (a gained control overridden by a constraint). Real hand drag from plain rest: 7.87 -> 85.93 mm. CHST-Spine turned 30 deg about X / Y / Z: 8.89 / 55.53 / 0.02 -> 105.38 / 195.27 / 14.13 mm. HIP-Spine turned 20 deg: 7.65 -> 333.39 mm. Combined IK-spine pose: 17.22 -> 287.45 mm. A 2 mm drag from every joint at rest in this state: 3.79 -> 255.88 mm, worst of 6 starts 95.40 -> 392.66 mm. Kit-style follow rows (`e3_*_T`, `follow`): 14.30 / 23.95 -> 54.46 / 43.85 mm. This is the case the earlier review predicted for a one-line gain fix. Files: `dd_*_T`, `mi_*_T`, `e3_*_T`. The same map with the spine in FK state is much better in 4.1. Maps LIKO and LIKOR have no row worse than 1 mm in the 25 starts x 4 roles of `d_drags.py` (`scripts/cmp_dd.py LIKO|LIKOR`).
2. Map T, 6 of 550 kit pinned rows are worse by more than 1 mm (same 275 starts, v3 puppet against 4.1; `scripts/cmp_pinned.py T`): `keyed180|FK-Forearm.R|+X|euler` hand miss 43.09 -> 60.01 mm, `keyed180|FK-Shoulder.R|-X|euler` 109.31 -> 116.50 mm (both with the puppet's limits clamping the read by 134 to 154 deg), `keyed_ik` hand 15.47 -> 18.92 mm, `combined_ik_0` 16.62 -> 20.00 mm, `ik_target_move|IK-Hand.R|-lat` 11.48 -> 14.72 mm, `combined_ik_1` 6.88 -> 8.11 mm. On LIKO: none.
3. Map T, kit `keep` (Euler FK keys, drag at frame 11): all joints at frame 16 40.4 -> 44.5 mm and mesh 40.9 -> 52.0 mm (frames 11 and 5 are better: 134.1 -> 106.8 and 83.9 -> 51.1 mm). Remembered-pose drift through the rig, hand: 50.0 -> 62.4 mm (the foot is better, 91.3 -> 16.1 mm). Cause not isolated.
4. FK fit at the crouch pose: 0.007 -> 0.014 mm (T), 0.004 -> 0.014 mm (LIKO). Far below 1 mm; reported because the Rigify report names the same small rise.
5. Map LIKO (ORG bones as `bone`, both versions): 0 of 554 pinned rows worse by more than 1 mm. Map LIKOR (v3 reads the deform bones, 4.1 reads the ORG bones): 4 rows worse, all hips or hand drags from IK starts with a puppet-limit clamp of 15.6 to 36.8 deg (`scripts/cmp_pinned.py LIKOR`): `combined_ik_1` hips miss 0.86 -> 81.98 mm (the pinned part moved falls 80.99 -> 7.22 mm), `body_turn_ik|TORSO-Spine|Y|90` hips pinned part moved 0.88 -> 11.75 mm (miss falls 88.71 -> 1.45 mm), `combined_ik_0` hips miss 82.60 -> 88.85 mm, hand miss 16.83 -> 19.82 mm. Two of them are the miss and the pinned move trading places. The same rows in v3 on LIKO equal 4.1 on LIKO to the printed digit, so the cause is reading the ORG bones with the puppet's limits, not the 4.1 write.
6. Touch, micro-drag, keys, fit, drift, hold, memory, LIKO and LIKOR: nothing else worse (`results/KIT_COMPARE_V3_V41_LIKO.json`: the numbers that went up by more than 1 are maxima and counts over a longer start list (277 against 151 starts: pinned maxima, the old absolute-write column) and the iteration count of one IK fit row, 3 -> 10 updates).

## 8. What the map still cannot say

Taken from the earlier review and not re-measured in this run, except the 37.4 mm check rows and the body-control rotation:

- A body part whose control set depends on a switch (FK-Spine and FK-Chest in FK state, CHST-Spine in IK state). LIKO and LIKOR work around it by using the limb `ik.target` slot for CHST-Spine on spine2; that is a stretch of the field's meaning.
- A control that turns several joints by fractions (FK-Spine turns DEF-Chest by 1.0 and DEF-Spine by 0.5; the check keeps flagging 37.4 mm on `hips` and `spine2` for that reason).
- A body control that also rotates: now kept by the writer, but the map has no way to say which joint it turns.
- An IK goal clamped by a Limit Distance (the rig's real goal is `IK-M-Foot`, not the control).
- Twist about the spine axis on Stretch-To bones (only visible on the neck and shoulder above).
- Gain on a control that a constraint overrides in one switch state (the map has one gain per control).
- Toes: `FK-Toes` also bends the toe sideways (earlier review: 11.46 deg about both X and Z); the map has one hinge. This run only saw the toe_L axis 2.29 deg off in the 4.1 check of LIKOR.

## 9. Not tested

- `live_lengths` on or off (not run), flipped limbs (kit row 27: not run), a real gained limb in a flipped mode, window and operator runs, undo, auto key, NLA, drivers on written channels.
- Quaternion and axis-angle controls exist on this rig only because I switched `FK-UpperArm.L` in memory; the rig's own controls are Euler. No CloudRig control with a native quaternion mode was tested.
- Constant interpolation in `dragkeys` (the kit runs Bezier and linear only there).
- The cause of the stored-IK-spine failure, the cause of the 56 mm in `dragkeys`, and of the keep frame 16 rise were not isolated.
- v3 with `read` (v3 ignores the field; the v3 column on LIKOR means "deform-bone read"). The v3 kit was not run on LIKOR as a whole; v3 touch, pinned and the probe scripts were.
- The puppet-only drift and magnet are solver-only and identical between versions (kit compare); not re-examined.
- Maps with the toe_L axis corrected, or with any other correction after the first check (none was made).

## 10. Files

- `maps/` (three maps, `map_notes.txt`), `scripts/` (own probes and runners), `results/` (every json; `CASE_TABLE.json`, `SUMMARY.json`, `DRAG_STATS.json`, `KIT_COMPARE_*.json`), `logs/` (one log per run, kit lane files, freeze checks), `kit_v4_1_T/`, `kit_v4_1_LIKO/`, `kit_v4_1_LIKOR/`, `kit_v3_T/`, `kit_v3_LIKO/` (whole kits: `results/`, `logs/`), `rig/rig_copy.blend` (copy of the rig, read only use).
