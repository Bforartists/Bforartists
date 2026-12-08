# Puppet mode test v3: Mixamo control rig, light biped

Rig: `split\rigs\mixamo__biped_light.blend` (armature `MX RIG BIPED Light`, 25 deform bones in one plain chain, 666 vertices, height 1854 mm). Opened read-only, the add-on was not loaded. Headless Bforartists 5.3.0 (Blender 5.4.0 Alpha core), `-b --factory-startup -t 1`, fresh user resources inside this folder, no autoexec. The kit hashes were checked before and after (all 20 OK). The kit ran from a copy in `code\`. All kit steps exited 0, no `Traceback` in any log.

Folder: `<work>\engines\mixamo\`. Map: `mixamo__biped_light.json`. Check: `results\check_map_first.json`, `results\check_map_final.json`. Map log: `map_corrections.txt`. Results: `results\`. Logs: `logs\`, `kit.log`. Script that wrote the first map: `make_first_map.py`.

## Result in one paragraph

The rig fits the map format with no workaround. The first `check` had 0 problems, so there is no map correction and no before/after pair. Touch from user-made poses is clean (worst mesh move 0.025 mm on 159 starts). The tool holds the feet when a hand is dragged (0.04 mm within limits). The weak spot is the hips drag: on 19 of 159 starts a pinned foot moves 24 to 91 mm. Hand drift through 200 cycles is 82 to 395 mm, as on Rigify.

## Table (Rigify value from `PUPPET_REPORT_V3.md`, v3 map; mm unless stated)

| # | Item | Rigify v3 | Mixamo value (file, key) |
|---|---|---|---|
| 1 | Map: joints, controls written, controls with no parent or constraints, workarounds, unfilled fields | not listed in report | 27 joints (22 real, 5 tips, 57 dof). 33 controls written (22 FK, 1 body, 4 IK targets, 4 poles, 2 toe IK). 10 parent-less or constrained (see below). Workarounds: none. Unfilled: pole `enable` (rig has no pole on/off property, field is optional, `check` notes it 4 times). `mixamo__biped_light.json`, `check_map.json` |
| 2 | Check: problems, rest vs deform, FK single worst, hinge axis angles, fixed with control | 4 problems at first run, 0 final; hinges: elbows 0.0, toes 0.0, knees 5.7 deg | 0 problems at first run. Rest vs deform 0.002 mm (toe_L). FK single control worst 0.005 mm. Hinge angles: elbow L 0.085, elbow R 0.081, knees 0.0 / 0.0, toes 0.0 / 0.0 deg. Fixed joints with a control: none. `check_map.json` |
| 3 | IK chains that change length, how stretch is off, props | not applicable for Mixamo | 4 IK chains (2 arms, 2 legs), none can change length. `use_stretch` False, `ik_stretch` 0 on all bones, no stretch property. Nothing to switch off. `ik_stretch` |
| 4 | Touch, from user poses: worst mesh, rig, control move, control turn; starts where old absolute write loses over 1 mm | mesh 89.19; 95 starts lose over 1 mm (171 starts) | 159 starts: mesh 0.025 (rest start, float noise), rig 0.008, control move 0.0001 mm, control turn 30.0 deg (a pole turn, reset to base as on Rigify). 48 starts where the old absolute write loses over 1 mm, worst 298.8 mm. `touch_rig_touch.json` |
| 5 | Touch by group | spine turns 8.83; unwritten body controls 22 to 89 | FK turns 66: 0.0004; body moves 6: 0.0; IK moves 24: 0.0; IK turns 12: 0.0; pole moves 24 and turns 6: 0.0; toe IK 6: 0.0; unwritten controls 6: 0.0001; combined 5: 0.008; keyed 2: 0.004 |
| 6 | Pinned parts in a real drag, hand and hips, within / beyond limits | hand within 0.01, hips 0.45; beyond 8.83 / 30.02 | Hand within (115 starts) 0.04, beyond (44) 0.20. Hips within 91.28, beyond 88.56. Hips starts with a pinned foot moved over 1 mm: 10 of 115 within, 9 of 44 beyond. `pinned_rig_pinned.json` |
| 7 | Target miss of the dragged joint (median, max) | hand 0.13 / 0.1 within, 11.0 beyond; hips 1.33 / 88.8 | Hand: median 0.03 within (max 15.2), 0.08 beyond (max 20.1). Hips: median 1.33 both, max 49.4 within, 85.7 beyond. Rows missing by more than 5 mm: hand 1 + 11, hips 4 + 2 |
| 8 | Memory: edits that still used the remembered pose; worst rig move | follow slider still used; object turned 5.5 | 2 of 7 edits still used the remembered pose (two unwritten non-body controls: `Ctrl_Foot_01_Left` turned, `Ctrl_FootRoll_Cursor_Left` moved). Worst rig move 0.0005 mm. Master moved or turned, object moved or turned: pose dropped, 0.00001 mm. `memory_rig_memory.json` |
| 9 | Keep over keys made with the rig's controls: written / changed; pinned limbs at frames 11, 5, 16 | FK 23 / 11: 0.2, 3.4, 3.9; IK 19 / 14: 0.3, 0.6, 0.5 | FK 23 / 12: 0.76, 0.27, 0.38. IK 19 / 11: 0.23, 0.10, 0.11. Puppet keys FK 23 / 8: 0.25, 0.09, 0.12. Keys only, no drag: 33 / 0, 0.0. All joints at frames 11 / 5 / 16 (FK): 109.4 / 43.7 / 49.9 (mesh 110.5 / 44.6 / 58.0). `keep_rig_keep.json` |
| 10 | Stretch off against an existing IK animation | 96.8 and 150.3 joints, 30 of 30 frames | 0.0 and 0.0, 0 of 30 frames (nothing to switch off). `stretch_rig_stretch.json` |
| 11 | Drift 200 cycles, no magnet, hand / hips / foot / chest | rest 97.7 / 29.8 / 128.6 / 32.8; crouch 83.5 / 0.4 / 16.1 / 8.1; reach+crouch 366.8 / 0.7 / 18.8 / 8.1 | rest 91.8 / 30.2 / 128.4 / 33.5; crouch 81.7 / 0.35 / 17.0 / 8.4; reach+crouch 394.7 / 0.79 / 19.2 / 8.4. `drift_rig_drift.json` |
| 12 | Magnet: bit for bit, solver alone, back miss, off-path 30 mm, tour cap 24 | 4 of 4 bit for bit per start; solver alone 0.8 / 25.6 / 27.8 / 30.7 (rest); 30 mm 102.8; cap 24 hand 2.58, chest 6.53 | Bit for bit 12 of 12 (drift 0.0, a cache). Solver alone (rest) 0.8 / 25.9 / 28.2 / 31.3, crouch 0.6 / 0.4 / 0.1 / 8.3. Back miss alone (rest) 0.03 / 4.07 / 0.97 / 8.94. Off-path hand: 3 mm miss 3.0; 10 mm 8.97; 15 mm 9.23; 20 mm drift 49.3, 30 mm drift 102.7 (crouch 102.8), miss 0.08. Tour cap 24: hand 3.25 (rest) 2.38 (crouch), chest 6.79 and 5.57, first return off the start at 27 or 28; unlimited 0.00. `magnet_rig_magnet.json` |
| 13 | Drift through the rig, remembered and re-read | hand 83.5, foot 16.1 (1 re-read); re-read 94.5 / 60.0 | Remembered: hand 81.7, foot 17.0 (1 re-read). Re-read at every press: hand 81.7, foot 17.0 (400 re-reads). `rigdrift_rig_rigdrift.json` |
| 14 | FK fit, skinned mesh puppet vs rig | joint 0.00; mesh max 18.12 | Joint max 0.004, angle max 0.02 deg (worst joints print 0.0). Mesh max 0.006, p95 0.005. Twist / swing split: the kit does not write one. `t1_t2_fit_shift_mesh.json` |
| 15 | IK fit as found (the tool's number) and stretch off; chain ratio min | 28.29 found, 0.52 off; ratio not listed | Found 1.00 joint max (angle 0.25 deg), mesh 1.02. Stretch off identical (1.00). Ratio min 0.99999. The reach pose does not settle (10 updates, 0.55 mm). |
| 16 | Lag during a drag (mesh max); snap on release | FK 29.46 | FK lag 25.6, snap 1.19. IK lag 7.0, snap 0.42 |
| 17 | Round trip through keys: FK / IK found / IK off | FK 0.001, IK found read-back 28.29, off 0.52 | FK read-back vs solved 0.004 max; IK found 0.55 max; IK off 0.55 (same). Frame 1 vs rest 0.002 (FK), 0.006 (IK). `t3_roundtrip.json` |
| 18 | Foot hold slip: IK / FK / FK plus keys / after retiming | FK 18.99, retimed 19.05, IK 0.15, off 0.06 | IK 0.049, FK 20.4, FK retimed 20.5, FK with generated keys 0.004. `t4_foot_hold.json` |
| 19 | v2 touch (worst skeleton move) | 0.00 default; legacy FK 508.29 | `press_e` 0.00 in FK and IK (found and off). `legacy` 501.5 FK, 539.7 IK. `touch_fk.json`, `touch_ik.json` |
| 20 | Quality (`press_e`): drag miss, pins, free joints, iterations, ms | miss 5.54 (knee excluded), pin 0.004 | Miss max 29.6 with the knee drags, 6.1 without. Pin error max 0.10. Free joints moved max 0.000003 deg. Iterations max 15. ms median 6.0, p95 max 14.8. `quality_q.json` |
| 21 | Writer with Child Of / Armature | 28.29 / 28.29 / 3275.79 | Parented 0.55, v2 writer on Child Of 0.55, v1 writer on Child Of 845.5 (reach) and 747.1 (crouch). On Armature: v2 0.55, v1 202.1 (crouch). `r3_writer.json` |
| 22 | Heavy meshes: update cost | 1.1 / 12.3 / 45.4 ms | 666 / 170k / 680k vertices: 0.49 / 7.9 / 29.2 ms median (timings, other processes ran). Subdivision modifier present but off. `heavy_update_cost.json` |
| 23 | Euler flips in keys | not checked | Not checked. All 22 FK controls are Euler XYZ, so the risk exists. |

## What failed

1. **Hips drag from user poses: a pinned foot moves.** `pinned_rig_pinned.json`, role hips, 159 starts: 19 starts move a pinned foot by more than 1 mm (24 to 91 mm). The puppet reaches the target (skeleton miss 1.4 mm in these rows), so the miss is in the rig fit. The starts:
   - knee control turned 30 deg on X or Z, both legs (24.5 and 30 deg clamp, 82.6 and 23.9 mm): same cause as on Rigify, the puppet clamps a bent-back knee and reads a different pose than the rig has;
   - foot IK control moved: down 91.3 mm (16.3 deg foot turn), forward 9.3, back 14.8, sideways 12.0 mm, both feet. The puppet limit clamp is only 0.0 to 0.7 deg here, so the clamp does not explain these. A foot target pulled down puts the leg at full reach, which a non-stretching IK cannot hold. I did not check this by a separate test, so this is a guess;
   - four combined poses (28.8 to 88.6 mm).
   In a separate group the hips drag misses by 49.4 mm from a foot FK or foot IK turn on X (pinned foot orientation holds the hips, as on Rigify's foot Y, 88.8). Hand drags from the same starts hold the feet to 0.2 mm, so the foot hold itself works.
2. **Hand drift** over 200 out-and-back drags, no magnet, grows steadily (81.7 mm crouch start, 394.7 mm reach start). The magnet hides it (0.0, a cache). Off-path returns 20 and 30 mm drift 49 and 103 mm.
3. **Rest-start hips drift** 30.2 mm and foot 128.4 mm within the first cycles (25.9 and 28.2 mm after one cycle), same as Rigify.

IK on twisted or back-bent joints (the test instructions' caution): the touch test stays 0.0 on IK target moves and turns and on pole moves, because the solver is not involved in a zero drag. The real-drag rows from those starts are where the damage shows (item 1). Whether the control rig alone puts the joint wrong in those poses (tool not involved) was not isolated: I did not run the rig's IK from a rest-like pose against the start pose. Earlier review of this rig says the IK cannot hold knee or elbow twist (up to 65 deg of rotation error, wrong by 180 on back-bent joints).

## Map corrections

None. `map_corrections.txt` says so. First check (`check_map_first.json`) equals the final (`check_map_final.json`): 0 problems, hinge angles 0.0 to 0.085 deg. No before/after of touch and pinned exists because nothing changed.

## What the format could not express

Nothing needed a stop. Items in the list of limits that touch this rig, with no map workaround written:

- Shared hips structure. Item 5 and 6: `Ctrl_Hips_Free` (pivot at the waist) is listed as the hips FK control and `Ctrl_Hips` as `translate`. `Ctrl_Hips` turns the whole body about the hips head, `Ctrl_Hips_Free` turns pelvis and legs but not the spine. This is the "double control" case. The map lists one control per role, the other rotation freedom is not written. Touch and pinned show no harm from it, hips-drag failures are listed above.
- Unwritten controls (limit 6): `Ctrl_Master` (world root), `Ctrl_Foot_01_*`, `Ctrl_FootRoll_Cursor_*`, none listed. The memory test shows `Ctrl_Master` moved or turned drops the pose (good), the two foot helpers do not (harmless here: rig moved 0.0005 mm).
- Pole on/off property: none exists (always on). The field is optional and the kit ran without it.
- Mesh has a Subdivision Surface modifier (off in the viewport) after the Armature modifier. Not expressible, not needed.

## How long the map took, what a rig description should have supplied

One pass, about 10 minutes: one script run of 40 lines, one inspect run, one `check` run, no correction. Reading the two earlier reviews and the Rigify map was the bulk. A draft map from the earlier review was not needed (it was in the old format and had a pole enable workaround that the optional field removed).

Information I needed and a rig description should hold:
- which control turns each deform joint in FK (22 entries; the earlier measurer got clavicles and feet wrong, the reviewed truth fixed them);
- which control is the body mover (`Ctrl_Hips`) and which is the hips rotation (`Ctrl_Hips_Free`), and that they differ in pivot and reach;
- the IK switch bone and property (`ik_fk_switch` on the hand and foot IK controls, 0 = IK) and that it is per limb;
- pole controls, and that they are Child Of other controls (arm poles on `Ctrl_Hips`, leg poles on the foot IK control, so turning the foot swings the knee);
- IK targets are Child Of `Ctrl_Master`;
- no stretch;
- toe tip bone;
- forward is -Y, up is +Z.

## What an animator would notice on this rig

| what | number |
|---|---|
| a click without moving changes nothing on poses made with the rig's controls | 0.025 mm worst mesh move, 159 starts |
| dragging a hand holds the feet | 0.04 mm within the puppet limits |
| dragging the hips from a pose with a knee bent back or a foot target pulled low moves a planted foot | 24 to 91 mm, 19 of 159 starts |
| after many drags back and forth the hand ends up elsewhere | 82 mm (crouch start), 395 mm (reach start) after 200 cycles |
| keys made by a hand drag change other frames | whole body 44 to 110 mm at frames 5, 11, 16 (the legs stay within 0.8 mm) |
| the tool has no effect on stretch | no stretch on this rig |
| moving the world root, the armature object or the master after a drag | the pose is re-read, no harm (0.00001 mm) |

## Engine facts the code read from the bones

- Controls are Euler XYZ (22 of 22 written FK controls); deform and mechanism bones are quaternion. Local Location on every bone.
- Parent-less controls with Child Of: 4 IK hand and foot targets (target `Ctrl_Master`), 2 leg poles (target the foot IK control), 2 arm poles (target `Ctrl_Hips`). Two FK arm controls (`Ctrl_Arm_FK_*`) have a Copy Location from the clavicle control. The 10 are listed in `check_map.json`.
- Deform bones copy one bone each (Copy Transforms or Copy Rotation, weighted by the IK/FK switch drivers). The hips deform bone copies `Hips_Free_Helper`.
- The hand deform bones copy rotation only, not position, in both modes.
- IK: 4 two-bone IK constraints, 500 iterations, no stretch.
- The IK foot control is the root of the foot-roll stack, the real target is `Foot_IK_target_*` (not mapped).
- Locked channels, gains and limits on controls: not checked (the kit reported none; I did not read them).

## Not checked

- Euler 180-degree flips in keyed curves (row 23).
- Whether the hips-drag foot failures come from the control rig's IK alone (no separate rig-only test run).
- Windowed runs, undo, GPU, NLA, non-Bezier keys, other subjects (heavy, tail), the add-on.
- Timings are indicative, three processes ran at once.
