# Puppet kit, version 4: write-back fixes, measured on the Rigify light biped

Work folder: `<work>/kit/v4\`. Date of the runs: 8 December 2026.
Rig: `<rigs>\rigify__biped_light.blend` (never saved; every run poses the rig in memory). Map: the v3 Rigify map (`code/maps/rigify__biped_light.json`, sha256 equal to the v3 file). Headless Bforartists only, `-b --factory-startup`, a fresh user-resources folder per run, no `--enable-autoexec`.

Nothing was run on any other rig. Every statement below is about the Rigify light biped only.

## 1. What was changed, in one paragraph

Only the write-back from the puppet into the rig's controls changed (`code/puppet.py`, plus small edits in `check_map.py`, `puppet_tests.py`, `rig_tests.py`). The solver is the v3 solver: `code/solver/` is identical file for file (`diff` shows no difference in `skel_gen.py`, `solve_gen.py`, `ORIGIN.txt`). Every changed line in `puppet.py` carries a `V4` comment. `code/FREEZE.txt` lists the 23 files and their sha256; the result files record the sha256 of the `puppet.py` and `rig_tests.py` they ran with, and they match `FREEZE.txt`.

## 2. How the comparison was made

- v3 and v4 side by side with the same `rig_tests.py` (the v4 one, which has the new starts) and the same map. Only the puppet code differs: `PUPPET_CODE` points at `v3/code` for the v3 runs (`run_t.sh`, `run_h.sh`, `run_ref4.sh` in this folder). So the starts are identical.
- Rig-level tests: 327 starts (171 that v3 already had, 156 new), 22 zero-length drags per start (one per puppet joint) for `touch`, and a real hand drag and hips drag per start for `pinned`.
- "Touch" = press and release with no mouse movement. The pose and the mesh must not change. Units: mm on the evaluated mesh (max vertex move), mm or degrees on the control channels.
- `v4` = default code. `v4L` = the same code with the optional `live_lengths` switched on (`PUPPET_LIVE_LENGTHS=1`).
- Result files: `results/<run>/…json`; the numbers below name the file. `results/SUMMARY_V3_V4.json` collects them (made by `tools/summarize4.py`). `results/KIT_COMPARE_V3_V4.json` compares the whole frozen kits (`kit_v3/`, `kit_v4/`).
- Not cited anywhere: `_exploratory/` holds earlier runs made while the code was still changing (kept so that the history is visible; its numbers are not used except where the text says so).

## 3. Summary

| Defect | v3 | v4 | Status |
|---|---|---|---|
| 5.1 location of FK controls zeroed (touch, 18 starts, 30 to 50 mm) | mesh 51.61 mm, control moved 50.00 mm | mesh 0.0001 mm, control 0.000 mm | fixed on Rigify (see F1b below) |
| 5.2 body control rotation reset (touch, 8 starts, 30 and 90 deg) | mesh 30.05 mm, control moved 261.75 mm and turned 90.00 deg | mesh 0.001 mm, 0.000 mm, 0.000 deg | fixed on Rigify |
| 5.3 Euler continuity (6 starts, key at 200 deg, frames 1 to 21) | mesh 1692.9 mm, turn per frame 29.6 to 77.0 deg | mesh 0.001 mm, 29.6 deg (the curve itself) | fixed on Rigify |
| 5.3 quaternion sign (80 starts: 72 limb and spine controls, 4 torso, 4 hips) | torso 1924.1 to 2584.1 mm (4 starts); the 72 others 0.0023 mm or less; hips 221.17 mm (a limit clamp, not the sign) | torso 0.0 mm; the 72 others 0.0015 mm or less; hips 0.001 mm | fixed on Rigify |
| 5.6 gain 2 (made in memory, head control) | children predicted 22.92 deg off; touch 21.55 mm | 0.016 deg; touch 0.0001 mm | fixed for the touch and the prediction; a real drag is unchanged (miss 9.03 mm in both) |
| 5.11 flipped limb (write mode `ik` from FK, `fk` from IK) | 75.6 / 103.2 mm rig / mesh (worst start) | 75.6 / 103.2 mm | not improved. The literal relative write on the rig's own matrices is worse (1090.7 / 1117.1 mm) |
| 5.10 read bone | check refuses an ORG bone (16 problems, stops) | check accepts `read`; arm twist error 17.17 deg becomes below 0.5 deg with ORG bones read | implemented and checked on Rigify |
| 5.7 lengths read at press | scale along bone: pinned feet move 20.05 mm, touch 20.03 mm | default (off): touch 0.096 mm, pinned 13.98 mm; on: touch 0.096 mm, pinned 0.34 mm | optional, off by default (it makes 4 starts worse when on) |
| All 327 starts, worst touch | 221.17 mm; 31 starts over 1 mm | 0.096 mm; 0 starts over 1 mm | |

## 4. Per defect

### a. Location of FK controls zeroed (5.1)

- Changed: `Rig.write` (`puppet.py`). A control written by rotation now keeps the location it has (`B[:3,3] = pb.location`) instead of getting zero.
- F1b (an addition not on the task list, found because it was needed): after the change above one start was still 19.99 mm off (`fkloc|spine_fk.001|up|40mm`) and the hips control keyed 200 deg stayed 221.17 mm off. Cause: the body control keeps the puppet's anchor joint (`spine2`) on the puppet's position, and the puppet cannot hold a location offset of an FK control, so the body control moved to remove the difference. Fix: `capture_base` stores the difference between the rig's anchor and the puppet's anchor at press, and `translate_residual` keeps it. Files: `Rig.capture_base`, `Rig.translate_residual`. The run without this fix is `_exploratory/pre_anchor_fix/results/v4_touch/touch_rig_touch.json` (fk_loc worst mesh 19.99 mm, hips keyed 200 deg 221.17 mm, unwritten body controls 89.19 mm, scale along the bone 20.03 mm).
- Test: `touch`, group `fk_loc`. A written FK control with a free location axis is moved 30, 40 or 50 mm (directions front, up, side in turn), then all 22 joints are grabbed with no movement. 18 starts.
- Before: worst mesh 51.61 mm, worst control move 50.00 mm (`results/v3_touch/touch_rig_touch.json`, group `fk_loc`). After: 0.0001 mm and 0.000 mm (`results/v4_touch/…`).
- Real drags (hand and hips) from the same starts (`pinned`, group `fk_loc`): pinned part moved 30.0 mm and dragged joint missed by 40.0 mm in v3; 0.99 mm and 2.9 mm in v4 (`results/v3_pinned`, `results/v4_pinned`).
- Side effect, measured: the "unwritten control" starts (a tweak, hips or chest control moved by hand, 12 starts) go from 89.19 mm to 0.001 mm on touch, and the memory test's "unlisted body control moved 0.2 m" edits go from 213.44 mm and 42.24 mm to 0.000 mm (`kit_v3/results/memory_rig_memory.json`, `kit_v4/results/memory_rig_memory.json`). The remembered pose is still used in the same 3 edits in both versions (the three property edits `neck_follow`, `head_follow`, `torso_parent`): that finding (5.14) is not fixed, only its effect on a touch.

### b. Body control rotation reset (5.2)

- Changed: `Rig.write`. The `translate` control and pole controls keep their basis rotation (`Ra = rb @ current basis rotation`) instead of getting the base rotation.
- Test: `touch`, group `body_turn`: the `torso` control turned 30 and 90 deg about each of its three axes (FK), and about the axis nearest to up in IK. 8 starts.
- Before: mesh 30.05 mm, control move 261.75 mm, control turn 90.00 deg. After: 0.001 mm, 0.000 mm, 0.000 deg. Pole controls: a pole turned 30 deg lost 30.00 deg in v3 (group `pole_turn`, 12 starts); 0.00 deg in v4. Pole control location jumps (`worst_pole_move_mm`): 0.001 mm in both; no pole jump was seen on this rig in either version.
- Not fixed: a hips drag after the torso was turned 90 deg in IK misses by 89.2 mm in both versions (`results/*_pinned`, start `body_turn_ik|torso|Z|90`, the read is clamped by 160 deg, see 5.9).

### c. Euler and quaternion continuity (5.3)

- Changed: `Rig._set_basis` (Euler: `to_euler(mode, current euler)`; quaternion: negate if the dot product with the current value is negative; axis-angle: axis sign) and `Rig.make_continuous`, called by `Rig.key_controls` before a key is inserted (Euler turns shifted by whole turns to the value of the existing curve at that frame; quaternion sign fitted to the curve at that frame; no curve, no change).
- Test: `touch`, group `keyed_past180`, 86 starts. Each written control (23, including the body control) is keyed 0, 100, 200, 100, 0 deg at frames 1, 6, 11, 16, 21, in both turning directions. Euler controls: about the first free axis. Quaternion controls: about the first free axis and about an oblique axis. The press and release is at frame 11, the tool's key step keys the written controls at frame 11, then frames 1 to 21 are evaluated and compared with the same frames before. The row keeps the largest mesh change over the 21 frames and the largest per-frame turn of any written control.
- Euler (6 starts: head, both shoulders, two directions each): mesh change over the frames 1692.9 mm (v3) against 0.001 mm (v4); the largest per-frame turn 77.0 deg (v3) against 29.6 deg (v4, the same as before the touch, so it is the curve itself).
- Quaternion (80 starts): v3 breaks only the torso control: 2466.3, 2009.5, 2584.1 and 1924.1 mm over its four starts. The 72 starts on the limb and spine controls were fine in v3 (0.0023 mm or less), because the sign that Blender gives a matrix happened to agree with the keys. The 4 hips starts are the clamp case below. v4: 0.004 mm or less on all 80.
- The quaternion per-frame turn of 147.9 deg appears before and after in every quaternion start: it is the keyed curve itself (the components are interpolated one by one by Blender), not damage by the tool.
- Files: `results/v3_touch`, `results/v4_touch`, rows with `group == keyed_past180`, key `sweep`.
- A start that is not clean in either version: the hips control (`spine_fk`) keyed 200 deg is beyond the puppet's limits (read clamped by 134 deg). The touch is 221.17 mm in v3 and 0.001 mm in v4 (after F1b), but a hand drag from it misses by 172.3 and 122.6 mm in v3 and 181.7 and 148.5 mm in v4. That is the clamped read (5.9), not continuity. It is worse in v4 for the drag (see section 7).

### d. Gain other than 1 (5.6)

- Changed: `Rig.write`. The control's orientation that the children are predicted from is now the one really written (`Ra = rb @ scaled rotation`); a gained control is written relative like the others: the change since press is scaled by the gain (`Lp @ scale(Lp.T @ R, gain)`, `Lp` = the basis rotation at press, stored by `capture_base`). Absolute writes (no press) scale the whole rotation, as before.
- Test (`ref_scripts/t_gain.py`, run through `run_ref4.sh`): Rigify has no gained control, so one was made in memory: the Copy Transforms that drives `ORG-spine.006` from the `head` control gets influence 0.5, and the test map (`code/maps/rigify__biped_light__gain2_test.json`) says gain 2.0 for the head. It is a model of a gain, not a rig that has one.
- Prediction (a head turn of 0.4 rad written absolute, then predicted against evaluated orientation of the head control): 22.92 deg (v3) against 0.016 deg (v4). Touch with the head control turned 30 deg about its three axes: worst mesh 21.55 mm (one axis) against 0.0001 mm. Joint fit error of the same writes: identical in both (0.0009 mm; 3.89 mm on the twist axis, a puppet limit).
- Real head drag, 0.05 of height forward: head joint misses its target by 9.03 mm in both versions; pinned feet move 0.022 mm in both. So the drag is not changed by the fix (the solver is the same).
- Files: `results/gain_v3/gain.json`, `results/gain_v4/gain.json`.
- Not tested: a rig with a real gain (the CloudRig spine controls with gain 2.0 of finding 5.6), a constraint that overrides the gained control, Euler and quaternion controls with gain at once (the head here is Euler).

### e. Flipped limbs use the same relative write (5.11)

- Changed: `Rig.capture_base` no longer skips controls of a limb whose mode is flipped. Such a control cannot use the matrix the rig has at press: an IK target in FK mode, or an FK control in IK mode, was not driving the pose. So its press matrix is made by `Rig.virtual_matrix`: the matrix that puts the control on the press pose (the same formulas as the old absolute write, at zero change). The write then runs through the one code path.
- Test: `ref_scripts/t_flip.py` (the v3 reviewer's script, run unchanged through `run_ref4.sh`): press, flip the switches, zero-length write, release. Results: `results/flip_v3/flip.json`, `results/flip_v4/flip.json`.
- Result: no improvement. v3 and v4 agree to the printed digit on all 8 starts: FK to IK from the asymmetric pose 75.6 mm rig / 103.2 mm mesh, with wrist 75.0 / 102.5, keyed mid-pose 28.5 / 35.3, user IK pose to FK 49.0 / 54.7, with wrist 48.1 / 48.7, rest 0.0.
- Why: with a press matrix that puts the control on the press pose, the relative write is the same as the absolute one by arithmetic. What is lost is what the IK pose cannot reproduce from the FK pose (and the reverse), which no write rule changes.
- The literal reading of "same relative write" (press matrix = the matrix the rig has at press, env `PUPPET_FLIP_BASE=stale`, `results/flip_v4stale/flip.json`) is much worse: 1090.7 / 1117.1 mm (FK to IK, asymmetric), 567.5 / 580.5 mm (keyed), 365.2 / 367.7 mm (IK to FK). The IK target stays where it was, away from the hand. It is kept in the code only for this measurement.
- Open: the only thing that would help is snapping the new mode's controls onto the pose with the rig's own tools, which the tool does not have.

### f. Read bone per joint, accepted by `check_map.py` (5.10)

- Changed: new optional joint field `read` (`Rig._build_skeleton`, `Rig.joint_world`, `Rig.translate_residual`, `check_map.py`, `puppet_tests.py` twist split). The rest geometry still comes from `bone`; position and orientation are read from `read`. `check_map.py` accepts a non-deform `read` bone (it only notes it), checks that it exists, and the rest-pose check (`rest_vs_deform_mm`, must be below 0.5) still applies.
- Test: a map copy `code/maps/rigify__biped_light__readorg.json` reads 16 joints (clavicles, arms, forearms, hands, thighs, shins, feet, toes) from the `ORG-` bones, which are not deform bones.
- Check: `results/v4readorg_check/check_map.json`: 0 problems, rest 0.0008 mm, FK fit 0.0012 mm. The same ORG names given as `bone` without `read` are refused by both v3 and v4 (16 problems, check stops with "nothing posed"): `results/v3orgnoread_check`, `results/v4orgnoread_check`. So `read` is the way.
- FK fit with the ORG read (`results/v4readorg_fit/t1_t2_fit_shift_mesh.json`, 15 poses) against the DEF read (`results/v4_fit/…`): worst angle error 17.17 deg at `uarm_L` (all twist, swing 0.00) becomes below 0.5 deg for every arm and leg joint (the list drops angles below 0.5 deg); the worst is now `spine1` 11.20 deg in both. Joint position error 0.0017 mm in both. The skinned-mesh difference between puppet and rig (max 18.1 mm, a skinning model effect, not a read effect) does not change.
- Not tested: reading from non-deform bones on Auto-Rig Pro, CloudRig, Rig Creator or Mixamo. The reviews name the candidates; none was run.

### g. Segment lengths and scale (5.7)

- Changed: new `Rig.refresh_lengths` (puppet offsets = rest direction times the length the rig has now, from the distance between a joint and its parent; clamped to 0.5 to 2.0) called by `Rig.read_pose` and `DragSession.press`. It is about 15 lines. It is off by default (map field `live_lengths`, env `PUPPET_LIVE_LENGTHS`) because it is a trade.
- Test: `touch` and `pinned`, group `scale_length` (the bone's own axis of each written FK control times 1.08, 22 starts), and the group `unwritten_control` (a tweak, hips or chest control moved by hand).
- Scale along the bone, touch (the control scaled by hand, nothing dragged): v3 20.03 mm; v4 0.096 mm and v4L 0.096 mm. (Most of that is F1b, not the lengths.)
- Scale along the bone, hand and hips drags: pinned part moved, worst start: v3 20.05 mm; v4 (off) 13.98 mm (the shin and thigh controls still fail); v4L (on) 0.34 mm. Dragged joint miss, worst start: 20.01 mm (v3); 5.14 mm (v4); 1.33 mm (v4L, the same as at rest).
- Made worse by turning it on: starts where an unwritten tweak control moves a joint sideways, hips drag, pinned part moved: `foot_tweak.L|up` 3.18 mm to 44.70 mm, `shin_tweak.L|up` 1.14 mm to 74.28 mm (and the right-side copies). The puppet takes the joint's new distance as a longer or shorter bone but cannot take its new direction.
- Files: `results/v3_pinned`, `results/v4_pinned`, `results/v4L_pinned`. Decision: off by default. A tester should try it on rigs with length or scale controls and report both.
- Not tested: non-uniform scale on a parent, scale on the body control.

## 5. The wider touch test (findings section 6)

All in `results/v3_touch/touch_rig_touch.json` and `results/v4_touch/touch_rig_touch.json`; both ran the same 327 starts.

| Start group (n) | What it does | v3 worst mesh (mm) | v4 worst mesh (mm) |
|---|---|---|---|
| `fk_loc` (18) | FK control location moved 30, 40, 50 mm | 51.61 | 0.0001 |
| `body_turn` (8) | body control turned 30 and 90 deg | 30.05 | 0.001 |
| `keyed_past180` (86) | key at 200 deg: mesh at the touch frame / largest change over frames 1 to 21 | 221.17 / 2584.08 | 0.0025 / 0.0041 |
| `scale` (22) | a free scale axis times 1.08 | 0.078 | 0.078 |
| `scale_length` (22) | bone axis times 1.08 | 20.03 | 0.096 |
| `unwritten_control` (12) | a control the map does not list, moved by hand | 89.19 | 0.001 |
| the other v3 groups (`fk_turn`, IK, poles, body move, combined, keyed, rest) (159) | | 8.83 | 0.003 |
| all (327) | | 221.17 | 0.096 |

- Starts where the touch changes the mesh by more than 1 mm: 31 (v3), 0 (v4).
- The quaternion keys past 180 deg were clean in v3 on every control except the torso. So on Rigify the quaternion defect is real but narrow. The Euler defect is not narrow (all 6 Euler starts).
- `scale` (slight scale across the bone): both versions leave 0.078 mm at `spine_fk.002` and `.003`. Nothing was fixed or broken there. Scale across the bone moves no joint on Rigify.
- A 1.08 scale on a control that changes a length is covered above (g).
- The v3 `fk_turn` group (a spine control turned 30 deg) is 8.83 mm in v3 and 0.001 mm in v4. F1b removes it. The cause of the 8.83 mm (the body control chasing the puppet's anchor after a clamped read) is inferred from the finding 5.9 and from the fact that F1b removes it; it was not isolated separately.
- The v3 kit's own start groups (without the new ones) give the v4 side the same: `kit_v4/results/touch_rig_touch.json`.

## 6. Whole kit, regression check

The whole kit (`run_kit.sh`, 22 steps, no Traceback in any log) ran for v3 (`kit_v3/`) and v4 (`kit_v4/`) on the same rig and map. `tools/compare_kits.py` compares every result file leaf by leaf (timings ignored): `results/KIT_COMPARE_V3_V4.json`.

- Identical (0 leaves differ): drift (crouch, rest, magnet), quality, stretch, magnet, heavy cost.
- Within 0.01 mm on the pinned and fit rows that matter: map check (IK fit as found 12.4331 against 12.4311 mm), the puppet-keyed `keep` case (frames 5, 11, 16: 43.41 against 43.41 mm), drift through the rig (remembered hand 83.50 against 83.49 mm, foot 16.07 against 16.07 mm).
- Foot hold (`t4_foot_hold`): FK slip 18.99 mm in both; retimed 19.05 mm in both; keys made by the puppet 0.038 mm in both; IK as found 0.147 mm in both. FK fit: joint max 0.0022 mm (v3) and 0.0017 mm (v4); IK fit as found 28.29 mm in both (the IK stretch, not touched).
- Different: memory (worst rig move after an unlisted body control was moved: 213.44 mm in v3, 0.0005 mm in v4); the v2 touch rows `touch_fk.json` and `touch_ik.json` change by 0.01 mm or less; fit iteration counts (`updates_run`) are fewer in v4 for some IK-stretch-off rows (9 to 4); `t3_roundtrip` and `r3_writer` differ in small amounts (largest change in the Child Of writer check: 3173.34 to 3176.42 mm in a row of the old v1 writer comparison; the v2 writer rows moved by 0.002 mm).

## 7. What got worse

1. With `live_lengths` on (`v4L`): 4 starts get worse on a hips drag (pinned part moved 3.18 to 44.70 mm, 1.14 to 74.28 mm, each on both sides). It is off by default for that reason.
2. Default v4: 2 rows get worse on a real hand drag: `keyed180|spine_fk|+oblique|quat` dragged joint miss 172.3 to 181.7 mm, and `keyed180|spine_fk|-oblique|quat` 122.6 to 148.5 mm. The start is the hips control turned 200 deg, beyond the puppet's limits (clamp 114.6 deg). The pinned parts on those two starts are better (173.42 to 0.01 mm, 157.42 to 0.03 mm). The cause of the larger miss was not isolated; it is in the clamped-read family (5.9).
3. No touch start is worse in v4 (`worst_mesh_mm` of every one of the 327 v4 starts is below or equal to v3, tolerance 0.01 mm).
4. Flipped limbs: no change, and the literal variant is much worse (e), so it is not the default.

## 8. What was left alone, and what was not tested

Left as the task said, not touched: drift over repeated drags, targets beyond reach, the IK target gap, blended IK/FK switches. Their numbers did not change in the kit comparison (drift files identical, `magnet` identical).

Not fixed although seen in the pinned test (same numbers in v3 and v4):
- A read clamped by the puppet's limits (5.8, 5.9): starts with a control beyond a limit still leave the pinned part moved (the group `fk_turn` hips drag: pinned 23.43 mm and miss 88.83 mm in both; `body_turn_ik|torso|Z|90` 89.2 mm miss; keyed 200 deg shin control, hips drag: pinned part moved 372.74 mm in both; `combined` starts 30.02 mm). Rows with pinned part moved over 1 mm: 61 of 654 (v3), 33 of 654 (v4).
- Starts within the puppet's limits (clamp 2 deg or less, 352 rows): worst pinned part moved 89.19 mm (v3), 13.98 mm (v4).
- The remembered pose is still used after the same 3 property edits in both versions.

Not tested at all:
- Any rig other than the Rigify light biped. No claim about Mixamo, Auto-Rig Pro, CloudRig or Rig Creator.
- A window run, the modal operator (`drag_op.py`, unchanged; it flips switches after the press, which is the order the flip test copies), undo, or the animation keying with Auto Key on.
- Axis-angle rotation mode (the code path exists; no Rigify control uses it).
- Controls with a real gain, the body control with a constraint parent, non-uniform scale, a `read` bone on other engines, blended switches.
- `rig_tests.py drift/magnet/rigdrift` through the new write on other starts: they ran in the kit and match v3, no more.

## 9. Files

- `code/` (frozen, `FREEZE.txt`), `code/maps/` (the v3 map, the v2 map, and three test maps: `…__readorg.json`, `…__orgbone_noread_test.json`, `…__gain2_test.json`).
- `MAP_GUIDE.md`, `TEST_INSTRUCTIONS.md` (for the testers of other rigs).
- `run_t.sh`, `run_h.sh`, `run_ref4.sh`, `run_wave1.sh`, `run_wave2.sh`, `run_wave3.sh`, `ref_scripts/` (`t_flip.py`, `t_gain.py`, `rvc.py`, `t_touch.py`, `inspect_cons.py`), `tools/` (`summarize4.py`, `compare_kits.py`).
- `results/` (JSON, one folder per run), `logs/`, `kit_v3/`, `kit_v4/`, `tmp/`, `_exploratory/`.
- Logs of the runs: `logs/<run>.log`. A line `exit 0 <run>` in `logs/wave1.txt`, `wave2.txt`, `wave3.txt`. Wave 1 and wave 2 ran the v3 side and a first v4 side; the v4 side was run again in wave 3 after F1b (the first v4 side is in `_exploratory/pre_anchor_fix/`).
