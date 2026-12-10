# Puppet kit 4.1 on the Mixamo control rig, light biped

Rig: the Mixamo control rig light biped (armature `MX RIG BIPED Light`, 25 deform bones, 666 vertices, character height 1854 mm). Opened headless, never saved, the add-on was not loaded. Headless only (`-b --factory-startup`), own user resources inside this folder, no autoexec.
Kit: version 4.1 (frozen, 23 of 23 hashes OK before and after) and version 3 (frozen, 20 of 20 OK before and after). The solver is the same file in both.
Every v3 number below was measured again in this run, with the v3 puppet code on the same rig copy, the same map and the same starts (the v4.1 test file with `PUPPET_CODE` pointing at the v3 folder). No v3 number is copied from the old review. Where the old review gave the same number, I say so.
Units: mm and degrees. Mesh = largest vertex move of the evaluated mesh. "Control move / turn" = change of a control's location / rotation channel.
All paths below are inside this folder.

## Files

- Maps: `maps/mixamo_best.json` (the best map of the v3 review: tester's map with the ankle box x widened to 1.6 rad and the ankle rule to 85 deg), `maps/mixamo_tester.json` (the tester's map, byte copy). They differ only in those two ankle limits.
- Rig copy: `rig/mixamo__biped_light.blend` (same sha256 as the source).
- Scripts: `scripts/` (`run.sh`, `run_mx.sh` runners; `rig_tests_mx.py` = a copy of the kit's `rig_tests.py` with two marked patches, see "Method"; `mx_*.py` probe scripts adapted from the earlier review's probes; `mxlib.py`; `summarize_mx.py`; `compare_kits_mx.py`).
- Results: `results/<run>/*.json`, `kit_v41_best/results/`, `kit_v3_best/results/` (the whole kit each), `results/SUMMARY.json`, `results/KIT_COMPARE_V3_V41.json`.
- Logs: `logs/`, `kit_v41_best/logs/`, `kit_v3_best/logs/`.

## Method (what was run)

- A. Map and check: `results/check_best/check_map.json`, `results/check_tester/check_map.json`. 0 problems in both. Rest vs deform 0.002 mm. Hinge axes 0.085 / 0.081 deg (elbows), 0.0 (knees, toes). No fixed joint with a control. 33 controls written.
  - **`read` bones: none added.** The old review showed no joint whose deform bone hides twist. I tested that again: every written FK control and the four IK controls were turned 40 deg (both ways, every free axis, 156 turns) and the pose the tool reads (limits off) was compared with the deform bones: largest joint angle error 0.0143 deg, twist 0.0000 deg (`results/twist_v41/twist.json`, script `scripts/mx_twist.py`). The deform bones copy one bone each. A `read` bone would change nothing here. So the "before and after" of a `read` bone does not exist for this rig, and I make no claim about the field on this rig.
- B. The whole kit, 22 steps, v4.1 on the best map: `kit_v41_best/`; v3 on the same map: `kit_v3_best/`. Leaf-by-leaf compare: `results/KIT_COMPARE_V3_V41.json`. No `Traceback` in any kit log.
- v3 against v4.1 on the 285 starts of the v4.1 start list (the kit's old and wide starts): `touch` and `pinned`, both maps (`results/touch_v3_best`, `kit_v41_best/results/touch_rig_touch.json`, `results/touch_v3_tester`, `results/touch_v41_tester`, same for `pinned`).
- C and D, own probes from the old review's starts (54 starts, each with touch, hand drag, hips drag, chest drag, foot drag, v3 and v4.1, both maps): `results/starts_{v3,v41}_{best,tester}/starts_all.json`.
- Keys past 180 deg: the kit's `touchkeys`, `dragkeys`, `repeat` (frames 1 to 37, keys at 1, 9, 17, 25, 33 turning one control 0, 120, 240, 360, 480 deg; touches at keys and between keys; Bezier, linear, constant). The kit's own run **crashes on this rig** (`results/stock_touchkeys_v41/`, `logs/stock_touchkeys_v41.log`): `StopIteration` in `key_start` (`rig_tests.py` line 664), because it looks for a quaternion control and every FK control of this rig is Euler. I did not edit the kit. I ran a copy, `scripts/rig_tests_mx.py`, with two marked patches: (1) `key_start` uses `Ctrl_Arm_FK_Left` and switches it to quaternion (or axis-angle) in memory; (2) the env var `MX_CONVERT=quat|axis` switches the rotation mode of every written FK control and the body control in memory before the rig is read (used for the wide touch starts in quaternion and axis-angle). **The Mixamo rig as delivered has Euler controls only. The quaternion and axis-angle rows are a test condition made by the tester, not a pose an animator has on this rig.**
- Files: `results/touchkeys_*`, `dragkeys_*`, `repeat_*`, `wide_euler_*`, `wide_quat_*`, `wide_axis_*`, `keep_euler_*`, `memflip_*`, `hold_*`, `fit_v3`, `hold_kit_v3`, `roundtrip_v3`.

## Summary table

"v3" and "v4.1" are numbers of this run. Where a cell says "same" both versions gave the same number to the digits shown.

| # | Case | v3 | v4.1 | Result file |
|---|---|---|---|---|
| 1 | Touch after a written FK control's location was moved 30 / 40 / 50 mm (12 controls with free location, 22 grabs each): mesh | 30.0 / 40.0 / 50.0 | 0.000 / 0.000 / 0.000 | `results/touch_v3_best`, `kit_v41_best/results/touch_rig_touch.json`, group `fk_loc` |
| 1b | same: control location change | 30.0 / 40.0 / 50.0 | 0.000 | same |
| 1c | same: hand drag from those starts, miss of the hand target | 29.98 to 49.98 (5 starts) | 0.03 (2 starts), 2.05, 2.71, 4.06 (3 starts: spine and shoulder controls). The drag after the touch is not perfect: the moved control's offset is still not fully in the puppet | `results/pinned_v3_best`, `kit_v41_best/results/pinned_rig_pinned.json`, rows `fkloc|...` |
| 2 | Touch after the body control `Ctrl_Hips` turned 30 deg, FK (3 axes): mesh / control move / control turn | 0.004 / 67.3 mm / 30.0 deg | 0.000 / 0.000 / 0.000 | same files, group `body_turn` |
| 2b | turned 90 deg, FK: mesh / control move / turn | 0.004 / 184.0 mm / 90.0 deg | 0.000 / 0.000 / 0.000 | same |
| 2c | turned 30 deg and 90 deg, IK (about the axis nearest to up): mesh | 0.005 and 0.002 | 0.000 | same |
| 2d | same: pole control position change (arm poles follow the body control) | 285.2 mm (30 deg), 779.1 mm (90 deg) | 0.000 | same, `worst_pole_move_mm` |
| 3 | Euler control keyed 0, 100, 200, 100, 0 deg at frames 1, 6, 11, 16, 21 (46 starts: 23 controls, both turn directions), touch at frame 11, frames 1 to 21 compared: mesh over frames, worst start | 2309.4 (46 of 46 starts over 1 mm) | 0.000 (0 of 46) | `results/wide_euler_v3`, `results/wide_euler_v41`, group `keyed_past180`, key `sweep` |
| 3b | same: mesh at the touch frame itself | 0.004 | 0.000 | same |
| 3c | same: largest turn of a control between neighbouring frames, after the touch (before the touch: 29.6) | 77.0 | 29.6 (the curve's own) | same |
| 3d | Euler, touch at a key and between keys, keys 0 to 480 deg, Bezier / linear / constant: mesh over frames 1 to 37 | 2223.6 to 2227.1 (Bezier, linear); 0.000 (constant) | 0.000 | `results/touchkeys_v3`, `touchkeys_v41` |
| 3e | Euler, real hand drag with keys: largest turn between frames, before the drag 20.5 deg: after | 143.8 | 20.5 | `results/dragkeys_v3`, `dragkeys_v41` |
| 3f | Euler, real hand drag at frame 11, keys on `Ctrl_Head` Z 170 to 200: whole body at frames 5 / 16 | 506.0 / 577.7 | 46.9 / 69.1 (an ordinary keyed drag gives 56.6 / 78.3 on other starts) | `results/keep_euler_v3`, `keep_euler_v41` |
| 3g | same, `Ctrl_Hips_Free` Z keyed 0 to 400 deg: legs at frames 5 / 16 | 1609.2 / 2018.2 | 0.43 / 0.61 (whole body 55.6 / 76.7) | same |
| 3h | same, `Ctrl_Hips` Z keyed 0 to 400 deg: legs at frames 5 / 16 | 1497.3 / 1776.9 | 0.42 / 0.60 (whole body 55.9 / 77.2) | same |
| 4 | Quaternion (every written FK control and the body control switched to quaternion in memory), keyed 0, 100, 200, 100, 0 deg, both directions, plain and oblique axis (92 starts): mesh over frames 1 to 21, worst | 2309.4 (4 of 92 starts over 1 mm) | 0.000 (0 of 92) | `results/wide_quat_v3`, `wide_quat_v41` |
| 4b | Quaternion, touch between keys, keys 0 to 480 deg: Bezier / linear / constant | 285.8 / 232.7 / 0.000 | 0.000 / 0.000 / 0.000 | `results/touchkeys_v3`, `touchkeys_v41` |
| 4c | Quaternion, touch at a key (all interpolations) | 0.001 | 0.000 | same |
| 4d | Quaternion, 50 touches in a row through the remembered pose, after 50: mesh over frames | 285.8 (Bezier), 232.7 (linear) | 0.000 | `results/repeat_v3`, `repeat_v41` |
| 5 | Axis-angle, touch at a key / between keys, Bezier: mesh over frames 1 to 37 | 1229.2 / 1212.8 | 0.000 / 0.000 | `results/touchkeys_v3`, `touchkeys_v41` |
| 5b | Axis-angle, linear | 1231.1 / 1162.4 | 0.000 / 0.000 | same |
| 5c | Axis-angle, real hand drag: largest turn between frames, before 20.5: after | 164.1 | 20.5 | `results/dragkeys_v3`, `dragkeys_v41` |
| 5d | Axis-angle, 50 touches through the remembered pose | 1212.8 | 0.000 | `results/repeat_v3`, `repeat_v41` |
| 5e | Touch rows: any channel changed, any key added (largest of 36 cases): channel change / new keys | 6.28 / 207 or 208 keys | 0.000 / 0 | `touchkeys_*` |
| 6 | Scale of a written control x 1.08 across the bone / along the bone (22 + 22 starts): mesh | 0.673 / 0.541 | 0.000 / 0.000 | `results/touch_v3_best`, `kit_v41_best/results/touch_rig_touch.json`, groups `scale`, `scale_length` |
| 7 | In-between IK/FK switch, hand drag (all limbs at 0.3 / 0.5 / 0.7, posed): hand miss | 21.7 / 58.1 / 35.9 | 21.7 / 58.1 / 35.9 (same) | `results/starts_v3_best`, `starts_v41_best`, rows `switch|...` |
| 7b | same, hips drag: pinned foot moved | 27.54 / 7.86 / 7.00 | same | same |
| 7c | same, touch | 0.000 | 0.000 | same |
| 8 | Hips drag, foot IK target pulled down 148 mm (target 147.3 mm short of the foot): pinned foot moved | 91.28 | 91.28 (same) | same, `rep|ik_foot_L_down8` |
| 8b | same, target down 37 / 74 mm (gap 36.1 / 73.2) | 36.12 / 73.19 | same | same, `reach|...` |
| 8c | same, target forward / back / sideways 148 mm (gap 9.2 / 14.8 / 12.0) | 9.27 / 14.83 / 12.05 | same | same |
| 8d | same, `Ctrl_Hips` raised 10 / 30 mm; turned 30 deg in IK (gap 9.0 / 29.0 / 49.6); foot roll sideways 50 mm (36.5); foot pivot -20 deg (54.8) | 9.06 / 29.05 / 49.63; 36.49; 54.80 | same | same |
| 8e | The rig alone (`Ctrl_Hips` moved down 93 mm by hand, no tool) moves the same foot by | 92.7 (down case), 9.3, 14.8, 12.0 | same (same rig) | same, `rig_alone_hips_down_ankles_mm` |
| 9 | Hand drags, pinned feet: all 285 starts, worst pinned foot move (within / beyond puppet limits) | 0.14 / 0.27 | 0.14 / 0.27 | `results/pinned_v3_best`, `kit_v41_best/results/pinned_rig_pinned.json` |
| 9b | Hips drags, pinned feet: starts over 1 mm; worst (within / beyond limits) | 16 + 22 starts; 91.28 / 379.62 | 16 + 22; 91.28 / 379.62 (same) | same |
| 9c | Rows where v4.1 is worse than v3 by more than 0.05 mm (pinned move or target miss), of 570 | not applicable | 0; 5 rows better (hand miss) | `results/SUMMARY.json`, `pinned_best.cmp` |
| 10 | Real drags from the 54 own starts: hand miss median / max; hips miss median; chest miss median; foot miss median | see D below | same | `results/starts_*` |
| 11 | FK fit, 15 poses: joint max / angle max / skinned mesh max | 0.0036 mm / 0.020 deg / 0.0057 mm | 0.0268 mm / 0.020 deg / 0.0315 mm | `kit_v3_best/results/t1_t2_fit_shift_mesh.json`, `kit_v41_best/results/t1_t2_fit_shift_mesh.json` |
| 12 | IK fit as found (the tool's number), 15 poses: joint max / angle max / mesh max / settled | 0.9999 mm / 0.248 deg / 1.015 mm / not settled in 10 updates | 1.0887 mm / 0.271 deg / 1.106 mm / settled in 4 updates | same |
| 12b | IK stretch off | identical to as found (no stretch on this rig) | identical | same |
| 13 | Foot hold slip between keys: IK / FK / FK retimed | 0.049 / 20.44 / 20.51 mm | 0.048 / 20.43 / 20.50 mm | `kit_v3_best/results/t4_foot_hold.json`, `kit_v41_best/results/t4_foot_hold.json`, own loop `results/hold_v3`, `hold_v41` |
| 13b | Foot hold, FK with keys the tool generated: slip / slip after retiming key B | 0.0039 / 107.05 mm | 0.0206 / 107.05 mm | same |
| 14 | Flipped limbs (write mode `ik` from an FK start, `fk` from an IK start), zero-length drag, rig / mesh, worst of 12 starts | 166.4 / 272.5 (IK arm pole in front to FK); elbow back-bent 25 deg to IK 102.4 / 140.0; knee back-bent 20 deg to IK 136.2 / 136.0; elbow bent 40 and twisted 60 deg to IK 23.5 / 94.7; straight, bent and wrist-only poses 0.1 / 0.1 | same, every row | `results/memflip_v3`, `memflip_v41` |
| 15 | Keys made by a real hand drag, other frames (all joints at frames 5 / 16 on a plain FK start) | 56.6 / 78.3 | 56.6 / 78.3 (same) | `results/keep_euler_*`, `kit_*/results/keep_rig_keep.json` |
| 16 | `keep` (kit): pinned limbs at frame 11 / 5 / 16, FK keys made with the rig's controls | 0.76 / 0.27 / 0.38 | 0.76 / 0.27 / 0.38 (same) | `kit_v3_best/results/keep_rig_keep.json`, `kit_v41_best/results/keep_rig_keep.json` |
| 17 | `keep` with `Ctrl_Hips` keyed 0 to 60 deg, FK / IK: legs at frames 5 / 16 | 71.5 / 87.8 (FK), 27.1 / 21.8 (IK) | 0.42 / 0.59 (FK), 0.12 / 0.18 (IK) | `results/keep_euler_v3`, `keep_euler_v41` |
| 18 | Memory test: edits that still used the remembered pose; worst rig move | 2 of 7 edits (two unwritten controls); 0.0005 | same 2; 0.0000 | `kit_*/results/memory_rig_memory.json` |
| 19 | Touch, all 285 starts, both maps: worst mesh / starts over 1 mm / worst control move / worst control turn / worst pole move | 50.00 / 8 / 779.1 mm / 160.0 deg / 779.1 mm | 0.025 / 0 / 0.000 / 0.000 / 0.000 | `results/SUMMARY.json`, `touch_best`, `touch_tester` |
| 20 | Drift 200 cycles (hand, hips, foot, chest; rest, crouch, reach+crouch), magnet, quality, stretch, heavy, v2 touch | - | 0 leaves differ from v3 | `results/KIT_COMPARE_V3_V41.json` |

Note on row 19: the 0.025 mm in the v4.1 column is the two `rest` starts. Control change is 0.000 there. v3 gives the same 0.025 on the same starts, so it is evaluation noise of the rig (the IK rest pose is not reproduced to the last 0.03 mm after a restore), not a write. I did not isolate its cause.
Note on rows 3 to 5: in 4.1 a touch writes nothing, so the touch rows read 0.000 by construction. They show that nothing is written. The rows that check what a real write does are 3e to 3h, 5c and 17 (real drags): they hold.

## D. Real drags from the same starts (v4.1 numbers; v3 is the same unless said)

From the 54 own starts, best map (`results/starts_v41_best/starts_all.json`); the tester map differs only in the foot start below.

- Hand drag (111 mm forward): miss median 0.03 mm (v3 0.04). Over 5 mm in v4.1: IK body turn 90 deg 19.4 mm (`hips|ik_CtrlHips_Z90`), elbow back-bent 25 deg 10.1, switch at 0.3 / 0.5 / 0.7: 21.7 / 58.1 / 35.9. In v3 three more starts were over 5 mm: `Ctrl_Hips_Free`, `Ctrl_Spine` moved 50 mm and `Ctrl_Spine2` moved 30 mm (50.0 / 50.0 / 30.0 mm). Pinned feet move at most 0.17 mm (v3 0.16).
- Hips drag (93 mm down): miss median 1.33 mm. Over 5 mm: leg pole to the side 78.6, body turned 90 deg about X 5.9. Pinned foot moves: 91.28 (target down 148), 82.58 (knee turned 30 deg on X, back-bent), 49.1 (knee back-bent 20 deg), 54.8, 49.6, 43.1, 36.5, 36.1, 73.2, 29.0, 27.5, 23.9 and so on, all as in the table rows 7 and 8. In every one of those starts the foot hangs short of its IK target, and the rig alone moves it by the same amount. 0 starts worse than v3.
- Chest drag (about 56 mm forward and down): miss median 9.44 mm (the spine's limit box stops it; same at rest); from starts with a foot gap the pinned feet move 25.9 to 31.3 mm (same gaps); with the leg pole to the side the chest target misses by 97.3 mm. Identical in v3 and v4.1.
- Foot drag (the other foot pinned): miss 0.60 mm at rest; 31 to 35 mm in the gap starts, 57.2 mm with the switch at 0.5. The pinned foot moves at most 0.22 mm (45.1 mm miss with the leg pole to the side). Identical in v3 and v4.1.
- Kit `pinned` (hand and hips, 285 starts) has the same worst numbers as rows 9 and 9b. Hand target miss: median 0.03 mm; starts over 5 mm: 29 in v4.1, 34 in v3 (the five better rows are the moved-control starts of row 1c); worst 81.27 mm (keyed 180 deg, clamped by the puppet's limits).
- Tester map against best map: the only difference in my own starts is a foot turned 30 deg on X (FK or IK): hips drag miss 49.41 mm with the tester's map, 1.33 mm with the best map, in both kit versions. The kit's `pinned` hips rows: 17 starts miss over 5 mm with the tester's map, 12 with the best map; hand rows 29 / 29 over 5 mm. Touch: identical in both maps.

## What is fixed on this rig (measured, v3 to v4.1)

- A zero-length drag no longer drops moved FK control locations: 30 / 40 / 50 mm of mesh to 0.000 (row 1).
- A zero-length drag no longer resets a turned `Ctrl_Hips`: control change up to 184.0 mm and 90 deg (FK), poles up to 779.1 mm (IK) to 0.000 (rows 2, 2d). Real drags keep the turn: legs at other frames 71.5 / 87.8 mm to 0.42 / 0.59 mm (row 17).
- Keys past 180 deg: Euler (rows 3 to 3h), quaternion (rows 4 to 4d) and axis-angle (rows 5 to 5d) no longer jump, at keys and between keys, with Bezier and linear keys, over every frame of the keyed range (frames 1 to 21 and 1 to 37). A touch creates no key and changes no channel (row 5e).
- Hand drags from starts with a moved control miss less: 30 to 50 mm to at most 4.06 mm (row 1c).
- Scale: touch moves the mesh 0.54 to 0.67 mm in v3, 0.000 in v4.1 (row 6).

## What is not fixed

(All measured, v3 equal to v4.1 unless noted.)

- Hips drag with a pinned foot hanging short of its IK target: 91.28 mm and the other starts of rows 8 to 8d. This rig has no stretch and its legs are at 99.9 % of full reach at rest, so any start that moves the target or the hips up leaves the foot short. The control rig alone does the same (row 8e). Cause is the tool keeping the IK target's offset from the foot at write time (the review's finding N4). Not touched by 4.1.
- Knee turned 30 deg on X (back-bent) or Z, hips drag: 82.58 / 23.9 mm (puppet read clamp, 24.5 and 30 deg). Keyed Euler legs past 180 deg: hips drag 379.62 mm, 131.32 mm (read clamp 154.5 and 91.2 deg). Both are puppet limit clamps.
- In-between IK/FK switch: hand drag misses 21.7 / 58.1 / 35.9 mm (row 7).
- Flipped limbs: 166.4 mm rig, 272.5 mm mesh worst (row 14).
- Body control turned 30 or 90 deg in IK, hand drag: 4.71 and 29.34 mm; 90 deg about X in FK hips drag 5.90 mm (puppet limits).
- Moved FK location still leaves a hand-target miss of 2.05 to 4.06 mm on three spine and shoulder controls (row 1c).
- Foot roll, foot pivot in IK (`Ctrl_FootRoll_Cursor_*`, `Ctrl_Foot_01_*`) used before a hips drag: pinned foot moves 36.5 and 54.8 mm (same as the gap).
- Drift over 200 out-and-back drags, as in v3: hand 91.8 mm at rest, 394.7 mm from the reach start; the magnet rows are a cache (0.0 with the magnet; solver alone and off-path numbers in `kit_v41_best/results/magnet_rig_magnet.json`, identical to v3 file: 0 leaves differ).
- The remembered pose is still used after two edits that, in FK, change nothing the tool reads (unwritten controls); the old review called this correct. 0.0000 mm rig move in v4.1.

## What got worse in 4.1 on this rig (measured, all small)

1. FK fit (the old absolute write of 15 poses): joint position error 0.0036 mm to 0.0268 mm, skinned mesh 0.0057 to 0.0315 mm (`t1_t2_fit_shift_mesh.json`). The Rigify report found the same kind of rise (0.0022 to 0.0108 mm). Still far below 1 mm. Cause not isolated.
2. IK fit as found: 0.9999 to 1.0887 mm, angle 0.248 to 0.271 deg. IK round trip read-back 0.5535 to 0.7024 mm, FK round trip 0.0036 to 0.0188 mm (`t3_roundtrip.json`). (In v3 the IK fit did not settle in 10 updates; in 4.1 it stops after 4. Part of the rise may be that earlier stop. Not isolated.)
3. Foot hold, FK with keys the tool generated: 0.0039 to 0.0206 mm. Still far below 1 mm.
4. Nothing else was found worse. 0 of 570 pinned rows, 0 of 285 touch starts and 0 of 108 own-start comparisons (54 starts x two maps) are worse by more than 0.05 mm (0.1 mm for the own starts), v4.1 against v3.

## What the map still cannot say

- The real IK target of the legs (`Foot_IK_target_*`, below the foot roll stack) and the chain between the animator's control and it. The tool keeps the control's offset from the foot. This is the cause of row 8.
- Two hips controls: `Ctrl_Hips` (body, pivot at the hips head) is the map's body control; `Ctrl_Hips_Free` (pelvis, pivot at the waist) is the map's hips FK control. A map lists one control per role.
- The IK/FK switch as a blend (a float), not two states (row 7).
- Foot roll, foot pivot, other helper controls that act only in IK.
- Location of FK controls as part of the joint (offsets, shrug): the tool now leaves it as found, but a drag still misses by about 2 to 4 mm when a spine or shoulder control is offset.
- Puppet joint limits: the map's limit boxes are copied from Rigify. The rig has no limits of its own on its FK controls. The best map opens only the ankle.
- Pole on/off property: none exists (optional field left out). No `read` bone is needed (checked, twist 0.0000 deg).

## Not tested

- `live_lengths` (on and off): not run. This rig has no stretch and no length control.
- The kit's own `touchkeys`, `dragkeys`, `repeat` for quaternion and axis-angle cannot run on this rig as delivered (crash above). The quaternion and axis-angle rows used a patched copy of the test file and an in-memory change of the controls' rotation mode. Not tested on a rig whose animator really uses quaternion or axis-angle on this rig.
- Real drag in quaternion and axis-angle mode: only `dragkeys` (a 10-move hand drag) and `repeat`; no hips, chest or foot drag with keys in those modes.
- Constant interpolation in `dragkeys` (Bezier and linear only); NLA, drivers on written channels, slotted actions.
- A gained control (this rig has none: all gains 1.0), a real gained limb in a flipped mode.
- The modal operator with real mouse events, undo, auto key through the operator, a window, GPU, timings.
- Foot roll combined with a target out of reach, other subjects (heavy, tail, other bodies).
- Why the `rest` starts show 0.025 mm of mesh change without any control change (same in v3).
- The hips-drag cause for `combined_ik_1`-type starts (which puppet limit stops it): not looked at again.

## Engine facts the code read from the bones

- 22 written FK controls plus the body control: all Euler XYZ, local location on. Deform and mechanism bones quaternion.
- 8 FK controls have free location (`Ctrl_Hips_Free`, `Ctrl_Spine`, `Ctrl_Spine1`, `Ctrl_Spine2`, `Ctrl_Neck`, `Ctrl_Head`, `Ctrl_Shoulder_*`); the arm FK and toe FK controls have a Copy Location that wins.
- 10 controls with no parent or with constraints: 4 IK hand and foot targets (Child Of master), 2 leg poles (Child Of the foot IK control), 2 arm poles (Child Of `Ctrl_Hips`), 2 FK arm controls (Copy Location).
- IK: 4 two-bone IK constraints, no stretch (`use_stretch` off, `ik_stretch` 0), nothing to switch off. Switch: `ik_fk_switch` on the hand and foot IK controls, 1 = FK, 0 = IK, a float.
