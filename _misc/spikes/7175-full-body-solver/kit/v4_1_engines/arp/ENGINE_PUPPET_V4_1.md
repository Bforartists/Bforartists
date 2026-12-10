# Puppet kit v4.1 on the Auto-Rig Pro light biped (arp__biped_light), with the v3 numbers beside it

8 December 2026. Rig: the Auto-Rig Pro (ARP) light biped of the master test file (armature and mesh as named in the maps). The rig file was opened read-only and never saved; every pose is made in memory. Headless only (`-b --factory-startup -t 1`), fresh user resources inside this folder, no autoexec, the ARP add-on was not loaded or run. The v4.1 code hashes were checked before the runs: 23 of 23 OK. The v3 code: 20 of 20 OK. Nothing in either code folder was edited.

Terms. **Touch**: press and release with no mouse movement; the pose must not change. **Drag miss**: distance between the dragged joint (deform bone head on the rig) and where the drag asked it to go. **Pinned foot moved**: largest move of the deform ankle or toe tip during a drag. **Clamp**: how far the puppet's joint limits change the pose it reads (degrees). mm are millimetres on the rig (character height 1788 mm). "v3" = frozen v3 puppet, "v4.1" = frozen v4.1 puppet, both run with the same v4.1 `rig_tests.py` so the starts are identical.

## What was run

- Maps (folder `maps/`):
  - `arp__best_read.json`: the best map of the v3 review. Upper arm and thigh joints are read from the result bones `arm.l/r`, `thigh.l/r` through the new `read` field. The deform bones still give the rest geometry. This is the main column ("best map"). Used with the v4.1 code.
  - `arp__best_asbone.json`: the same idea written as the review wrote it (result bones given as `bone`). The v3 code does not know `read`, so the v3 column of the best map uses this file. v3's own check lists 4 problems for it ("not a deform bone") and stops, the other steps run.
  - `arp__tester.json`: byte copy of the v3 tester's final map (twist-split deform bones for upper arm and thigh). The tester column.
- `check` (v4.1) on both maps: `results/check_best_read/check_map.json` and `results/check_tester/check_map.json`: 0 problems on both, first run is the final run (no map correction was needed; `results/check_map_first.json` and `results/check_map.json` are copies of the best-map check). Rest vs deform 0.0013 mm. FK single control worst 0.0024 mm. Hinge axes: elbows 0.00 and 0.03 deg, knees 0.13 and 0.10 deg, toes 0.00. No fixed joint has a control. The `read` bones are accepted ("allowed with a read bone"). The check's FK fit in the reach pose: worst joint angle error 0.031 deg (best map) against 2.96 deg (tester map).
- Whole v4.1 kit on the best map: `kit_v41/` (22 steps, all exit 0, no Traceback in any log). Whole v3 kit on the as-bone best map: `kit_v3/` (same). `results/KIT_COMPARE_V3_V41.json` compares them leaf by leaf (the v3 kit uses its own, older start list: 148 starts against 247, so the touch and pinned files are not like for like there; the like-for-like runs are `results/v3_best_*` and `results/v3_tester_*`, v3 puppet with the v4.1 test file).
- Extra runs of the v4.1 test file with the v3 and v4.1 puppets on both maps: `touch`, `pinned`, `fit`, `hold` (`results/v3_*`, `results/v41_*`).
- My own probe script `scripts/pr.py` (not part of the kit; measures deform bone heads, controls and the evaluated mesh itself). Sections: `loc`, `yaw`, `scale`, `switch`, `reach`, `euler`, `drags`. Output: `results/<v3|v41>_<best|tester>_pr_<section>/probe_<section>.json`. Opt-in `live_lengths` on: `results/v41LL_best_pr_*`, `results/v41_bestLL_*`.
- The kit's key tests (`touchkeys`, `dragkeys`, `repeat`) **crash on this rig** with the unpatched kit: `StopIteration` at `rig_tests.py` line 664 (`key_start`), because the test looks for a quaternion FK control and every FK control of ARP is Euler. Logs: `logs/crash_unpatched/`. I made a copy `scripts/keyskit/rig_tests.py` that differs in that one block only: the quaternion case uses the FK control `c_arm_fk.l`, switched to quaternion mode in memory. The axis-angle case already did the same switch. All key-test rows below come from that copy. The rig's own controls are Euler; the quaternion and axis-angle rows are therefore a mode switch made in memory, not something this rig does by itself.
- Not re-measured: the review's statement that `c_arm_twist_offset` and `thigh_twist` carry 0 deg of a 30 deg twist (taken from the old review; consistent with the FK fit numbers below). The review's cause of the 420 mm memory number (a test artefact) is also from the old review; the 420.8 mm itself was re-measured.

## Summary table

"best map" = `arp__best_read.json` for v4.1 and `arp__best_asbone.json` for v3. Where the two maps give the same number, one number is shown. "v3 / v4.1" are always measured in this run unless marked.

| # | Case | v3 | v4.1 | Result file |
|---|---|---|---|---|
| 1 | Touch after a written control's location was moved 30 and 54 mm (`c_root.x`, `c_spine_01.x`, `c_spine_02.x`, `c_neck.x`, `c_head.x`, `c_shoulder.l`; FK and IK; 26 starts): worst mesh move | 54.225 mm (control location set back by 54.004 mm) | 0.000 mm (control 0.000 mm) | `results/v3_best_pr_loc/probe_loc.json`, `results/v41_best_pr_loc/probe_loc.json` |
| 1b | Same, kit start group `fk_loc` (9 starts, 30 to 50 mm, 21 grabs each) | 50.001 mm mesh, 50.000 mm control | 0.000 / 0.000 | `results/v3_best_touch/touch_rig_touch.json`, `kit_v41/results/touch_rig_touch.json` |
| 1c | Hand drag after such a move: dragged hand miss, worst of the 26 starts | 54.03 mm | 3.05 mm (`c_spine_02.x` moved 54 mm, FK; 2.33 mm in IK); 0.21 mm for `c_spine_01.x` in IK; 0.03 mm for the rest | same probe files |
| 2 | Touch after the body control (`c_root_master.x`) yawed 35 deg: mesh / body control turn lost / pole or IK-control location jump | 0.002 mm / 35.000 deg / 321.2 mm | 0.000 mm / 0.000 deg / 0.0 mm | `results/v3_best_pr_yaw/probe_yaw.json`, `results/v41_best_pr_yaw/probe_yaw.json` |
| 2b | Same, 90 deg | 0.003 mm / 90.000 deg / 755.3 mm | 0.000 / 0.000 / 0.0 | same |
| 2c | Same, kit start group `body_turn` (8 starts, 30 and 90 deg) | control move 755.33 mm, turn 90.0 deg | 0.0 / 0.0 | touch files above |
| 2d | After a real hand/hips/chest/foot drag with the body control yawed 35 deg: body control turn lost | 35.0 deg in all four | 0.0 deg in all four | `probe_drags.json` (v3 and v41, best) |
| 3a | Keys past 180 deg, Euler (22 written controls, 2 directions, 44 starts): mesh change over frames 1 to 21 after a touch at frame 11 / largest per-frame control turn after (before: 29.6 deg) | 2309.4 mm / 76.96 deg | 0.000 mm / 29.60 deg | touch files above (`keyed_past180`, `sweep`) |
| 3b | Keys 0, 120, 240, 360, 480 deg, Euler (`c_root.x`), touch at a key / between keys, Bezier | 2223.6 / 2227.1 mm | 0.000 / 0.000 | `results/v3_best_touchkeys/touchkeys_touchkeys.json`, `results/v41_best_touchkeys/...` |
| 3c | Same, linear / constant interpolation | 2227.1 mm (linear), 0.0 mm (constant) | 0.000 / 0.000 | same |
| 3d | Same, quaternion (`c_arm_fk.l` switched in memory, oblique axis), at a key / between keys, Bezier | 0.0 / 292.6 mm | 0.000 / 0.000 | same |
| 3e | Same, quaternion linear between keys | 238.2 mm | 0.000 | same |
| 3f | Same, axis-angle, at a key / between keys, Bezier | 1258.2 / 1450.7 mm | 0.000 / 0.000 | same |
| 3g | Same, axis-angle linear | 1260.2 / 1470.2 mm | 0.000 / 0.000 | same |
| 3h | Touch on keys: raw channel changed (largest) / curves created, keys added (largest of 36 cases) / an existing key's value or handle changed | 6.28 / 195, 199 / 7.18 | 0.000 / 0, 0 / 0.000 | same |
| 3i | Real hand drag keyed, largest turn of a control between neighbouring frames (before the drag: 20.5 deg Euler and axis-angle, 64.9 deg quaternion): Euler / quaternion / axis-angle | 143.8 / 64.9 / 168.6 deg | 20.5 / 64.9 / 20.5 deg | `results/v3_best_dragkeys/dragkeys_dragkeys.json`, `results/v41_best_dragkeys/...` |
| 3j | 50 touches through the remembered pose, after 50: Euler / quaternion / axis-angle / quaternion linear / static hand-made pose | 2226.6 / 292.6 / 1036.9 / 238.2 / 0.005 mm | 0.000 for all five (0 keys added) | `results/v3_best_repeat/repeat_repeat.json`, `results/v41_best_repeat/...` |
| 3k | Keys of the rig's own controls, body yaw 150 to 230 deg (FK), touch at frame 11: largest step between frames (animation itself: 6.0 deg, 94.0 mm) | 59.2 deg, 890.4 mm | 6.0 deg, 94.0 mm | `results/*_best_pr_euler/probe_euler.json` |
| 3l | Same with both IK feet turned (IK; animation itself 24.1 deg, 108.4 mm) | 144.2 deg, 243.6 mm | 24.1 deg, 108.4 mm | same |
| 3m | Same as 3k, real hand drag 0.06 H keyed at frame 11 | 60.4 deg, 901.4 mm | 6.6 deg, 99.1 mm | same |
| 4 | Scaled pelvis control (`c_root.x` x 1.2): touch (mesh) | 0.001 mm | 0.000 mm | `results/*_best_pr_scale/probe_scale.json` |
| 4b | Same, hips drag, pinned foot moved (FK) | 17.61 mm | 17.61 mm | same |
| 4c | Same, foot drag, dragged foot miss | 22.49 mm | 22.49 mm | `probe_drags.json` |
| 4d | Same with opt-in `live_lengths` on (v4.1 only): hips drag pinned foot / foot drag miss | not available | 0.003 mm / 0.49 mm | `results/v41LL_best_pr_scale`, `results/v41LL_best_pr_drags` |
| 5 | In-between IK/FK switch 0.5 on all limbs, rest: hand drag miss / hips drag pinned foot | 80.45 mm / 0.01 mm | 80.45 mm / 0.01 mm | `results/*_best_pr_switch/probe_switch.json` |
| 5b | Switch 0.5, FK and IK posed differently: hand miss / hips pinned foot | 82.02 mm / 10.28 mm | 82.02 mm / 10.28 mm | same |
| 5c | Legs 0.3 and 0.7 on an IK pose: hips drag pinned foot | 26.65 / 26.97 mm | 26.65 / 26.97 mm | same |
| 5d | Same starts, touch (mesh) | 0.000 to 0.003 mm | 0.000 | same |
| 6a | IK foot target moved down 143 mm (leg straight, stretch off as found), hips drag: pinned foot moved / turned (the rig alone, body lowered 89 mm, no tool: 89.39 mm) | 87.99 mm / 16.1 deg | 87.99 mm / 16.1 deg | `results/*_best_pr_reach/probe_reach.json` |
| 6b | Same, target 8.9 / 17.9 / 35.8 / 71.5 mm down (rig alone 7.99 / 16.93 / 34.80 / 70.55) | 8.00 / 16.93 / 34.80 / 70.55 mm | same numbers | same |
| 6c | Same with `auto_stretch` 1 on the IK controls (any depth up to 215 mm) | 0.01 to 0.02 mm | 0.01 mm | same |
| 6d | IK hand target pushed out 0.04 / 0.08 / 0.12 H, hand drag miss (pinned feet 0.00 mm) | 8.06 / 14.50 / 19.73 mm | 8.06 / 14.50 / 19.73 mm | same (`hand_rows`) |
| 6e | Pinned foot moved, hand drags, all 247 starts (164 within the puppet's limits): worst | 0.54 mm | 0.54 mm | `results/v3_best_pinned/pinned_rig_pinned.json`, `kit_v41/results/pinned_rig_pinned.json` |
| 6f | Hips drags, 247 starts: pinned foot moved worst within limits (164) / beyond (83) | 87.99 / 372.74 mm | 87.99 / 372.74 mm | same |
| 6g | Dragged joint miss, 247 starts: hand median / max; hips median / max | 0.03 / 83.01 mm; 1.33 / 88.84 mm | 0.03 / 83.01 mm; 1.33 / 88.84 mm | same |
| 6h | Same, hand drags within the puppet's limits, miss max (the 49.99 mm are the `fk_loc` starts) | 49.99 mm | 14.50 mm | same |
| 7 | FK fit, 15 drags: worst joint angle error, tester map / best map | 22.37 / 0.035 deg | 22.37 / 0.036 deg | `results/v3_tester_fit`, `results/v41_tester_fit`, `results/SUMMARY_KIT_FIT_HOLD.json` |
| 7b | FK fit: joint position error max | 0.0027 mm | 0.0166 mm (worse, see below) | same |
| 8 | IK fit as found: joint max / angle max (tester map) / angle max (best map) | 0.5618 mm / 22.37 / 0.136 deg | 0.5607 mm / 22.37 / 0.138 deg | same |
| 9 | Foot hold slip: IK / FK / FK retimed | 0.057 / 19.00 / 19.07 mm | 0.057 / 19.00 / 19.07 mm | `kit_v3/results/t4_foot_hold.json`, `kit_v41/results/t4_foot_hold.json` |
| 9b | Foot hold with keys the tool made, best map / after retiming | 0.010 / 103.24 mm | 0.020 / 103.24 mm | same |
| 10 | Rig-level touch, 247 starts x 21 grabs: worst mesh / starts over 1 mm | 50.001 mm / 7 | 0.0045 mm / 0 | `results/SUMMARY_TOUCH.json` |
| 11 | Memory test: worst rig move after an edit it cannot see / edits that still used the remembered pose | 420.08 mm / 20 of 28 | 0.00 mm / 20 of 28 | `kit_v3/results/memory_rig_memory.json`, `kit_v41/results/memory_rig_memory.json` |

Tester-map column. The same cases were run with `arp__tester.json` for both versions (`results/v3_tester_*`, `results/v41_tester_*`). Every number in rows 1 to 6 and 9 is the same to the printed digit, except: row 5b hand miss 81.74 mm (v3 and v4.1) instead of 82.02 mm, the v3 axis-angle drag turn of row 3i (179.4 deg instead of 168.6 deg), the clamp numbers of the IK starts (79.4 and 158.9 deg for the yawed IK body, 20.4 deg for the 0.3 legs start; the best map gives 0.0, 48.9 and 1.3 deg), the hand-drag miss of the `c_root.x` start (unchanged), the hand drags of 3l (v4.1: 23.4 deg, 108.0 mm instead of 26.0 deg, 106.9 mm), and rows 7 and 8 (angle error 22.37 deg). Hand drags 6e/6g: the tester map has 121 starts within the limits against 164 for the best map (126 against 83 beyond), hand miss max 97.46 mm against 83.01 mm. Hips drag numbers do not change with the map (pinned foot 87.99 / 372.74 mm).

## What the kit's own tests say about the whole run (best map)

- v4.1 touch, 247 starts: worst mesh 0.0045 mm, worst control move 0.000 mm and turn 0.000 deg, in every group (`results/SUMMARY_TOUCH.json`). The 0.0045 mm is on the two `rest` starts, where the writer still wrote something. In v4.1 a touch writes nothing by construction, so these zeros show "nothing is written", not "a write would be right". The rows that test written values are the drags (rows 1c, 3i, 3k to 3m, 6, and section D).
- v3 puppet on the same 247 starts: worst 50.001 mm; 7 starts over 1 mm, all `fk_loc` starts (30, 40 and 50 mm; the other 2 `fk_loc` starts move no channel). The 8 `body_turn` starts only lose control position and turn (mesh 0.003 mm), and the 44 `keyed_past180` starts only show in the sweep over frames (row 3a).
- The v4.1 touch with the old absolute write measured for information (`absolute_rewrite_mesh_mm`): 92 starts lose over 1 mm with the best map (148 with the tester map). That is what the tool no longer does during a drag.
- Kit steps that did not change between v3 and v4.1 (0 leaves differ in `results/KIT_COMPARE_V3_V41.json`): drift (rest, crouch, magnet), magnet, stretch off against an existing IK animation (0.0 mm, 0 of 30 frames), heavy update cost. Drift through the rig differs by at most 0.02 mm; the writer check differs only in the number of updates.
- IK stretch: 4 chains can change length (`leg_ik.l/r`, `forearm_ik.l/r`, constraint "autostretch", influence 0 as found); the working IK is the `*_nostr` twin. Stretch off therefore changes nothing (same as v3).

## D. Real drags from the same starts

Dragged joint: hand = right hand, hips, chest = `spine2`, foot = left foot with the right foot pinned (feet pinned for the other roles). Drag sizes: hand 107 mm forward, hips 89 mm down, chest 96 mm (forward and down), foot 113 mm (forward and up). Columns: dragged joint miss (rig) in mm, pinned foot moved in mm. Same for v3 and v4.1 except where two numbers are given (v3 -> v4.1). Source: `results/v3_best_pr_drags/probe_drags.json`, `results/v41_best_pr_drags/probe_drags.json` (the tester-map files give the same drag numbers except the clamp-dependent rows named above).

| Start | Hand: miss / pinned | Hips: miss / pinned | Chest: miss / pinned | Foot: miss / pinned |
|---|---|---|---|---|
| rest FK | 0.03 / 0.01 | 1.33 / 0.00 | 9.13 / 0.00 | 0.59 / 0.00 |
| rest IK | 0.03 / 0.00 | 1.33 / 0.01 | 9.13 / 0.02 | 0.60 / 0.00 |
| FK asymmetric pose | 0.09 / 0.01 | 0.69 / 0.00 | 8.82 / 0.00 | 0.20 / 0.00 |
| IK pose | 0.04 / 0.00 | 9.68 / 0.08 | 26.26 / 0.11 | 0.08 / 0.00 |
| `c_root.x` moved 54 mm | 53.97 -> 0.03 / 0.01 | 1.33 / 0.00 | 46.16 -> 9.13 / 0.00 | 0.59 / 0.00 |
| `c_head.x` moved 54 mm | 0.03 / 0.01 | 1.33 / 0.00 | 9.13 / 0.00 | 0.59 / 0.00 |
| body yaw 35 deg, FK | 0.14 / 0.00 | 1.33 / 0.00 | 9.12 / 0.00 | 0.60 / 0.00 |
| body yaw 35 deg, IK | 4.83 / 0.00 | 1.47 / 2.08 (0.7 deg) | 9.22 / 2.05 | 2.77 / 0.01 |
| `c_root.x` scaled 1.2 | 0.03 / 0.06 | 1.33 / 17.61 | 9.13 / 17.44 | 22.49 / 0.16 |
| IK foot target 143 mm down | 0.03 / 0.04 | 1.40 / 87.99 (16.1 deg) | 9.17 / 28.68 | 33.85 / 0.00 |

Notes. The chest miss of 9.1 mm at rest is the solver's own miss (the skeleton misses by the same amount: the spine joint limits and spine sharing stop the drag), not the write. The foot drag miss of 22 and 34 mm is a rig-side miss (the skeleton misses 0.6 to 0.7 mm): in the scaled-pelvis start the rig's leg is longer than the puppet's, in the lowered-target start the straight IK leg cannot follow. The 54 mm location move of `c_root.x` is the case where v3 missed by exactly the move; in v4.1 it is fixed. After the yaw the drags are the same in both versions; only the lost body rotation (2d) changed. With opt-in `live_lengths` the scaled-pelvis drags become: hips pinned foot 0.00 mm, foot miss 0.49 mm (`results/v41LL_best_pr_drags`).

## Fixed on this rig (measured, v3 to v4.1)

1. Touch after a written control's location was moved (30 to 54 mm): 54.2 mm to 0.000 mm, FK and IK, 26 starts, plus the kit's `fk_loc` group (50.0 to 0.0 mm). A hand drag after such a move: miss 54.03 mm to at most 3.05 mm (see "not fixed" for the 3.05 mm).
2. Body control yaw 35 and 90 deg: the body control keeps its own turn (35.0 and 90.0 deg lost to 0.0), the poles and IK controls no longer jump (321.2 and 755.3 mm to 0.0). The mesh was never hurt at that frame (0.002 and 0.003 mm in v3).
3. Euler keys past 180 deg: after a touch, the mesh over the whole keyed range 2309.4 mm to 0.000 mm (kit group, 44 starts); the 480 deg test 2223.6 / 2227.1 mm to 0.000 mm, at keys and between keys. Real hand drag keyed: largest turn between frames 143.8 deg to 20.5 deg (the animation itself).
4. Axis-angle keys past 180 deg (control switched in memory): 1258.2 / 1450.7 mm to 0.000 mm; drag turn 168.6 deg to 20.5 deg.
5. Quaternion between keys (control switched in memory): 292.6 mm to 0.000 mm; 50 touches in a row: 0.000 mm and no keys added (v3: up to 2226.6 mm and 198 keys added).
6. A touch no longer creates curves or keys (195 curves, 199 keys added in v3, 0 and 0 in v4.1) and no longer changes the raw channel values (6.28 to 0.000).
7. Keys made with the rig's own controls (body yaw 150 to 230 deg), touch or drag keyed at frame 11: largest step 59.2 deg / 890.4 mm (touch) to 6.0 deg / 94.0 mm, which is the animation itself. IK version 144.2 deg to 24.1 deg.
8. Twist at the upper arm and thigh joints: with the `read` field and the result bones the FK fit angle error is 22.37 deg with the tester map and 0.036 deg with the best map (the same 0.035 deg v3 gets with the result bones as `bone`). So `read` replaces the result-bones-as-`bone` workaround that v3's check refused.
9. Memory test: the worst rig move after an unseen edit is 0.00 mm (v3 420.08 mm). The old review called the 420 mm a test artefact; the remembered pose is still used in the same 20 of 28 edits in both versions, so the cause is not fixed, only its effect on a touch.

## Not fixed on this rig

1. Pinned foot on a hips drag when an IK foot target sits below the straight leg's reach: 8.00 to 87.99 mm, identical to v3. The rig alone (body lowered 89 mm, no tool) gives 7.99 to 89.39 mm, so it is the kit's pin rule with this rig's straight legs and stretch off. `auto_stretch` 1 removes it (0.01 mm).
2. IK hand target out of reach: hand drag miss 8.06 / 14.50 / 19.73 mm, identical. Pinned feet stay at 0.00 mm.
3. In-between IK/FK switch: hand drag miss 80.45 to 82.02 mm, legs at 0.3 and 0.7: pinned foot 26.65 and 26.97 mm, identical to v3.
4. Hand drag after `c_spine_02.x` was moved 54 mm: still misses by 3.05 mm in FK (1.70 mm for 30 mm), 2.33 mm in IK. The puppet has no location freedom, so the rest of the move is a miss by about the turn times the offset. Hips drag pinned foot after `c_root.x` moved 54 mm in IK: 1.83 mm, same as v3.
5. Scaled pelvis control 1.2 (default code, live lengths off): hips drag pinned foot 17.61 mm, foot drag miss 22.49 mm, identical. The opt-in `live_lengths` removes both (0.003 and 0.49 mm).
6. Reads clamped by the puppet's joint limits: hips drag pinned foot 372.74 mm for the shin controls keyed 200 deg (clamp 154 deg), 11.77 mm for the body yawed 90 deg in IK (clamp 48.9 deg), identical to v3. 83 hips starts are beyond the limits with the best map (126 with the tester map).
7. Hips drag max miss 88.84 mm (same start list, same numbers). Slightly hyperextended knee and elbow starts (kit group `hyperext`, 16 starts): hips drag moves the pinned foot up to 31.64 mm in both versions. Chest drag miss 9.13 mm at rest, 26.26 mm on the IK pose.
8. Foot hold: FK slip 19.00 mm and after retiming 103.24 mm (keys made by the tool), identical. Drift, magnet and rig-drift results are the same as v3 (0 leaves differ in the kit compare).
9. The remembered pose is still used after property edits (20 of 28 edits), identical list.
10. Real drag of the 54 mm start and others are not changed by the anchor offset of v4 (F1b): on this map the anchor is the root joint, so it changes nothing, as the test instructions says.

## Worse in v4.1 than in v3 on this rig

1. FK fit (absolute write, 15 drags): worst joint position error 0.0027 mm (v3) to 0.0166 mm (v4.1), with both maps (`results/SUMMARY_KIT_FIT_HOLD.json`, `results/v3_tester_fit`, `results/v41_tester_fit`). The round trip through keys reads back 0.0008 mm (v3) against 0.0116 mm (v4.1) in the worst FK row (`results/KIT_COMPARE_V3_V41.json`, `t3_roundtrip`). Both are far below 1 mm. The Rigify report saw the same kind of rise (0.0022 to 0.0108 mm).
2. Foot hold with keys made by the tool, best map: 0.010 mm (v3) to 0.020 mm (v4.1). With the tester map it is 0.2019 mm in both.
3. With the opt-in `live_lengths` on (not the default): the hips drag with a stretch-leg tweak control moved up (`unwritten_move|c_stretch_leg.l/r|up`) moves the pinned foot 2.11 mm with it off and 74.58 mm with it on (`results/v41_bestLL_pinned/pinned_rig_pinned.json`, `kit_v41/results/pinned_rig_pinned.json`). Hand drag miss of a moved elbow-position control 3.27 to 4.35 mm. In the same run the scale-along-the-bone starts get better (pinned 8.42 to 1.56 mm) and the scaled pelvis is fixed (row 4d).
4. Nothing else. On the 494 pinned rows (247 starts x hand and hips), no row is worse by more than 0.05 mm in pinned foot moved or in drag miss (the largest increases are 0.01 to 0.02 mm). The kit `keep` rows differ by at most 0.01 mm (frames 5, 11, 16: 0.087, 0.249, 0.126 mm in v3 and 0.089, 0.251, 0.124 mm in v4.1 for keys made by the puppet). No touch row is worse.

## What the map still cannot say (this rig)

These are from the format's own list and from the old review; the v4.1 run did not add to them.

1. A second control for one joint: `c_thigh_b.l/r` (a second FK control of the thigh). Not listed; not tested by hand in this run.
2. A control's location as an animator channel: the map does not say that `c_root.x`, the spine, neck, head and shoulder controls have a location the animator may move. v4.1 keeps the location when it writes, but the puppet cannot hold it, so drags still miss by a few mm (item 4 above).
3. The body control's rotation as the animator's: v4.1 keeps it, but the map cannot say so.
4. Length inputs: `stretch_length`, `auto_stretch`, the knee and elbow position controls (`c_stretch_leg`, `c_stretch_arm`), control scale. Only the opt-in `live_lengths` reads lengths, and it fails on tweak controls moved sideways.
5. A blended switch value: the map has one value for FK and one for IK; in-between is rounded to one side.
6. Per-rig joint limits (ankle, foot roll, spine): they are copied guesses; they decide the clamped reads above.
7. The IK side of this rig: the real IK is on the `*_nostr` twin with no stretch, and the pole has no enable switch. The map's `ik_stretch` field only describes how to switch stretch off.
8. Twist-split segments: forearm and shin joints are still read from their deform bones. The FK fit shows no twist error there (below 0.5 deg), so no `read` bone was needed for them.
9. A flat deform chain: the puppet parent of each joint is written by hand in the map.
10. The kit's key tests assume a quaternion FK control exists. This rig has none; a quaternion control had to be made in memory.

## Not tested

- Flipped limbs (write mode `ik` from an FK start, `fk` from an IK start): not run on this rig.
- Quaternion and axis-angle controls as the rig's own: every ARP FK control is Euler. The quaternion and axis-angle rows switch `c_arm_fk.l` in memory.
- Constant interpolation in `dragkeys` (only Bezier and linear); the touch rows cover constant.
- Window runs, the modal operator with real mouse events, undo, auto key through the operator, NLA, drivers on written channels, shared actions.
- A real gain on this rig (none exists).
- `c_thigh_b` turned by hand, `c_root_bend.x`, foot roll controls, finger controls, `fix_roll` on a posed foot (the old review covered some of them with v3 only).
- A map that isolates the zero-length hips to spine1 segment (`root.x` and `spine_01.x` heads 0.0000 mm apart).
- A rig with stretch on as found (only `auto_stretch` 1 on the foot IK in the reach probe).
- Hand drags in a quaternion rig; other ARP bodies.
- The reason for the small rise in FK fit error (item 1 of the "worse" list) was not isolated.

## Files

- `ENGINE_PUPPET_V4_1.md` (this file).
- `maps/`: `arp__best_read.json`, `arp__best_asbone.json`, `arp__tester.json`.
- `scripts/`: `pr.py` (own probe), `keyskit/rig_tests.py` (kit test file with the one quaternion block changed), `env.sh`, `batch1.sh` to `batch6.sh` (the run lists), `summ_kit.py`, `compare_kits.py`.
- `results/`: one folder per run (`v3_*`, `v41_*`), `check_best_read`, `check_tester`, `check_map_first.json`, `check_map.json`, `SUMMARY_TOUCH.json`, `SUMMARY_PINNED_V3_V41.json`, `SUMMARY_TOUCHKEYS.json`, `SUMMARY_KIT_FIT_HOLD.json`, `KIT_COMPARE_V3_V41.json`. `results_old_pr_run1/` is a first run of the probe with two faults of my own (the animation was cleared between two keys in the Euler section, and the body-turn-after-drag field was missing); it is kept but not used.
- `kit_v41/`, `kit_v3/`: the whole kits (results, logs). `logs/`: one log per run; `logs/crash_unpatched/` holds the crashes of the unpatched key tests.
