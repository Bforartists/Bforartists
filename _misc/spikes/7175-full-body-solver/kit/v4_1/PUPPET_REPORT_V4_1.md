# Puppet kit versions 4 and 4.1, measured on the Rigify light biped

Work folder: `<work>/kit/v4_1\` (v4 stays untouched in `...\v4\`; the independent review of v4 is `...\v4\review\REVIEW.md`). Rig: `<rigs>\rigify__biped_light.blend` (never saved, every run poses it in memory). Map: the v3 Rigify map (sha256 equal in v3, v4, v4.1). Headless Bforartists only, `-b --factory-startup`, a fresh user-resources folder per run, no `--enable-autoexec`.

This report covers v4 and v4.1 together. Part A is version 4.1 (new). Part B is the version 4 report with the statements corrected that the review's section 9 lists; where the review's number differs from this author's, both are given and attributed ("review" = the independent review, "this run" = the author's runs). Every statement is about the Rigify light biped only. Nothing was run on another rig. The anchor-offset results of v4 (F1b) cannot carry over to maps whose anchor is the root joint.

# Part A. Version 4.1

## A1. What the review found, and what was changed

The review confirmed most v4 fixes and found two that did not hold, plus a code-reading item:

1. Axis-angle controls: keys past 180 deg still spun (review: 1346.7 mm in v3 and v4; a 240 deg key rewritten as -120), and a touch between keys got worse (947.4 to 1295.2 mm).
2. Quaternion touches between keys: the tool wrote a unit quaternion where the curve's value had length 0.9576, and changed neighbouring frames (review: 17.78 mm).
3. Gain on a flipped limb falls back to the old absolute scaling (review, code reading).

Changes (every line marked `V4.1` in `code/puppet.py`; the solver `code/solver/*.py` is byte for byte the v3 solver, `diff -rq` is silent, 23 files in `code/FREEZE.txt`, all OK; the result files record the sha256 of the `puppet.py` and `rig_tests.py` they ran with and they match):

- **A touch writes nothing.** (a) `DragSession.move`: a target within 1e-6 of the height of where the dragged joint already is gives the press pose itself, for the forms that start every move from the press pose (not the v1 form `legacy`, which the solver studies keep measuring). The solver stops at its tolerance and returned a pose up to 0.05 deg per joint away from the press pose; that was written to the rig. (b) `Rig.write` with `Rig._nil_change` and `Rig._depends_on`: a control is not written if its joint's solved change is nil (rotation change below 1e-9, position change below 1e-9), it is not part of a flipped limb, and nothing it follows (bone parents, constraint targets such as Copy Transforms, Child Of, Armature) was written in the same call. Its evaluated matrix is kept for the children. (c) `Rig._same_basis`: a basis within 2e-5 rad and 2e-6 m of the present one is not rewritten (compared on normalised columns; a first version used the trace and hid scale, found by the pinned rows `scale|spine_fk.001` and fixed before the final runs). (d) `Rig.key_controls` after a release: only the controls the session wrote are keyed (`DragSession.release` sets the filter; it is used only for the same frame and once). So no channel value and no key changes on a touch.
- **Axis-angle**: `_set_basis` keeps the angle nearest to the current one (a turn of 2 pi added), and `make_continuous` does the same against the F-curves at the key frame, with the axis sign fitted.
- **Quaternion**: `_set_basis` keeps the length of the current channel value (when between 0.2 and 5).
- **Gain on a flipped limb (item 4)**: not changed, and the reason is stated here. A flipped control has no press basis because its press matrix is the "virtual" one (`virtual_matrix`): the rotation the joint needs, without gain. Scaling a change since press from such a base would give the wrong result; scaling the whole local rotation by the gain is the correct computation, and it is the same arithmetic as the gained absolute fit that was measured (prediction of the head control 0.016 deg, `results/gain_v4_1/gain.json`). Not measured on a real gained limb in a flipped mode (Rigify has no such control; the in-memory gain model is a head control).
- Diagnosis switches (not options): `PUPPET_NIL=0` always writes, `PUPPET_SAMEB=0` does not compare the basis before writing.

Not attempted, as asked: clamped reads and the puppet's limits, flipped limbs' difference between FK and IK pose (75.6 to 422.8 mm), drift, reach, and the anchor offset being inert on other maps (documented in `TEST_INSTRUCTIONS.md`).

## A2. How v3, v4 and v4.1 were compared

`run_t.sh`, `run_h.sh`, `run_ref4.sh` run the 4.1 `rig_tests.py` (so the starts are identical) with the puppet of v3, v4 or v4.1 (`PUPPET_CODE`). New tests in `rig_tests.py`:

- `touchkeys`: one control keyed 0, 120, 240, 360, 480 deg at frames 1, 9, 17, 25, 33 in each rotation mode (Euler on the head, quaternion about an oblique axis on `upper_arm_fk.L`, the same control switched to axis-angle) and with Bezier, linear and constant keys; a touch (press, move to where the joint is, write, release, the tool's key step) at frames 9 and 25 (keys) and 13 and 21 (between keys), from 8 grabs. After each touch ALL frames 1 to 37 are compared with the animation before (largest vertex move of the evaluated mesh), plus every raw channel of every pose bone, and every F-curve (new curves, keys added or removed, change of an existing key's value or handles). 36 cases.
- `dragkeys`: a real hand drag (0.03 H forward, 10 moves) with the key step at the same frames (Bezier and linear), then the largest turn of any written control between neighbouring frames, before and after. A spin shows as tens of degrees more.
- `repeat`: 50 touches in a row through the operator's remembered pose (state key, as the operator does), each with the key step, on keyed starts between keys and on a static hand-made pose; compared after 1, 10 and 50 touches over all frames and all keys.
- Touch start group `hyperext`: a knee or elbow control turned 8 and 15 deg in each direction (one direction is slightly hyperextended). The whole `touch` test now has 343 starts (327 of v4 plus these 16) and `pinned` the same.

## A3. Results (v3 / v4 / v4.1)

Files: `results/<v3|v4|v4_1>_touchkeys/touchkeys_touchkeys.json`, `..._dragkeys/dragkeys_dragkeys.json`, `..._repeat/repeat_repeat.json`, `..._touch/touch_rig_touch.json`, `..._pinned/pinned_rig_pinned.json`; `results/SUMMARY_V3_V4_V41.json`.

| Case | v3 | v4 | v4.1 | Review's number (v3 / v4) |
|---|---|---|---|---|
| Axis-angle, touch at a key: mesh over frames 1 to 37, worst of 12 cases (mm) | 1204.03 | 1204.03 | 0.000 | 1346.7 / 1346.7 |
| Axis-angle, touch between keys (mm) | 1410.27 | 1204.03 | 0.000 | 947.4 / 1295.2 |
| Quaternion, touch between keys, Bezier / linear (mm) | 279.53 / 227.54 | 279.53 / 227.54 | 0.000 / 0.000 | 965.0 / 17.78 |
| Quaternion, touch at a key (mm) | 0.001 | 0.001 | 0.000 | 1168.2 / 0.002 |
| Euler, touch between keys (mm) | 438.81 | 0.000 | 0.000 | 1078.4 / 0.041 |
| Constant interpolation, all three modes (mm) | 0.001 (axis between keys: 0.000) | 0.001 | 0.000 | not tested |
| A touch: raw channel value changed, largest (rotation channel units) | 6.28 | 6.28 (axis), 0.5 (quat) | 0.000 | not stated |
| A touch: curves created / keys added (largest of 36 cases) | 224 / 227 | 224 / 227 | 0 / 0 | not stated |
| A touch: an existing key's value or handle changed (largest) | 7.18 | 7.18 | 0.000 | not stated |
| Real drag at a key or between keys: largest turn of a control between neighbouring frames, before the drag 20.5 deg (axis, Euler), 64.9 deg (quat). After, axis-angle | 155.4 deg | 143.8 deg | 20.5 deg | not tested |
| Same, Euler | 143.1 deg | 20.7 deg | 20.7 deg | not tested |
| Same, quaternion | 64.9 deg | 64.9 deg | 64.9 deg | not tested |
| 50 touches through the remembered pose, worst of 5 starts, after 50 (mm) | 1287.94 (axis) | 1203.77 (axis), 279.53 (quat) | 0.000 | v4: stays at its first value, no growth |
| Same, static hand-made pose after 50 (mm) | 0.0018 | 0.0017 | 0.000 | v4 0.003 to 0.013 |
| Touch, 343 starts (22 grabs each), worst (mm) | 221.17 | 0.096 | 0.0011 | v4 0.184 on its starts |
| Same, starts over 1 mm | 31 | 0 | 0 | |
| `hyperext` starts, touch (mm) | 0.0005 | 0.0003 | 0.000 | touch passes |
| `hyperext` starts, hips drag: pinned foot moved / miss (mm) | 31.6 / 1.4 | 31.6 / 1.4 | 31.6 / 1.4 | hips drag stops dead for 6.5 to 30 deg clamps |
| Pinned test, hand drags: worst pinned part / worst miss (mm) | 221.17 / 220.86 | 3.59 / 181.72 | 3.59 / 181.73 | |
| Pinned test, hips drags (mm) | 372.74 / 138.93 | 372.74 / 89.17 | 372.74 / 89.17 | |
| Pinned rows differing by more than 0.05 mm between v4 and v4.1 | | | 0 of 686 | |
| Gain model (head gain 2): predicted against evaluated orientation of the written control | 22.92 deg | 0.016 deg | 0.016 deg | |
| Gain model: touch with the head turned 30 deg | 21.55 mm | 0.0001 mm | 0.000 mm | v3 36.4 to 163.1 / 0.0002 |
| Flipped limbs, zero-length drag, worst start, rig / mesh | 75.6 / 103.2 | 75.6 / 103.2 | 75.6 / 103.2 | 422.8 / 442.9 on the review's starts, both |

The cases of the v4.1 columns were run at the same frames from the same starts as the v3 and v4 columns. In v4.1 a touch writes nothing, so the touch rows read 0.000 by construction: they check that nothing is written, not that a write would be right. The rows that check the written case are `dragkeys` (a real drag writes: the turn between frames stays at the animation's own 20.5 deg) and the unchanged pinned rows. In the quaternion `dragkeys` rows nothing differs between the three versions: with this start the sign was already right in v3; the quaternion defect in v3 and v4 was in the touch between keys.

## A4. Whole kit, regression

The whole kit (`run_kit.sh`, 22 steps, no Traceback in any log) ran for v4.1 (`kit_v4_1/`) and is compared leaf by leaf (timings ignored) with the v3 kit (`../v4/kit_v3/`) and the v4 kit (`../v4/kit_v4/`) on the same rig and map: `results/KIT_COMPARE_V4_V41.json`, `results/KIT_COMPARE_V3_V41.json`, `tools/compare_kits.py`. v4 and v3 kit results are the ones of the v4 report (frozen code, unchanged since).

- Identical to v4 (0 leaves differ): drift (crouch, rest, magnet), drift through the rig `drift_rig_drift`, quality, stretch, magnet, heavy cost.
- Within 0.1 mm: remembered-pose drift through the rig (hand 83.49 to 83.46 mm, foot 16.07 to 16.05 mm), `touch_fk`, `touch_ik` (v2 solver touch rows; the largest difference listed is 0.02 mm; the `legacy` form is measured as before because the touch rule applies to the press forms only), `rigdrift`.
- Foot hold: FK slip 18.99 mm in v3, v4 and v4.1; IK as found 0.147 mm; keys made by the puppet 0.038 mm (`results/*_hold`).
- Different, by design or small: memory test (a property edit moved the mesh 2.19 mm in v4, 0.000 mm in v4.1; the remembered pose is still used in the same 3 edits); fit iteration counts (`updates`) are lower in several rows; `t3_roundtrip` and `t4_foot_hold` per-frame fields differ in small amounts; `pinned_rig_pinned` and `touch_rig_touch` differ by position because the 4.1 start list has 16 more starts (compared by start name above: 686 pinned rows identical).

## A5. What got worse in 4.1

1. FK fit (absolute write, 15 poses): joint position error 0.0017 mm (v4), 0.0022 mm (v3), 0.0108 mm (v4.1) (`results/*_fit`). Also `check_map` fit pose "crouch": 0.0009 to 0.0108 mm. Still far below 1 mm. Cause not isolated; the nil and same-basis skips end some fit iterations earlier (fewer updates).
2. Keys at a drag frame, `keep` test: pinned limb joints at the neighbouring frames 5 and 16 after a drag from keys made by the puppet: 2.74 and 3.07 mm (v4) to 3.47 and 4.90 mm (v4.1); from keys made with the rig's controls: 3.36 and 3.86 mm to 3.78 and 4.54 mm (`results/*_keep`). Frame 11 and the all-joint numbers are equal. In v4.1 only the controls the drag wrote are keyed, so unchanged controls no longer get a key at the frame; the cause of the larger neighbour values was not isolated.
3. Nothing else was found worse (pinned and touch by name, kit files above).

## A6. Open items

- Not fixed (asked not to): clamped reads and the puppet's limits (the hips-at-200-deg hand drags 181.7 and 148.5 mm; hips drag 372.74 mm; the `hyperext` hips drags 31.6 mm); flipped limbs (75.6 to 422.8 mm); drift; reach; the anchor offset is inert on maps whose anchor is the root.
- Not tested: any other rig; the modal operator with real mouse events, undo, auto key through the operator; NLA, drivers on written channels, slotted actions shared by several objects; constant interpolation in `dragkeys` (only Bezier and linear); a real gained limb in a flipped mode (item 4 is argued, not measured); controls with scale in `touchkeys`; keys on a switch property between values.
- The touch rule hides a real defect if the rig's evaluated pose differs from what the controls hold (a constraint that overrides a written control): a touch then writes nothing but the rig stays where the constraint put it. That is the intended meaning of "nothing changes".
- The size of the 4.1 skip tolerances (2e-5 rad, 2e-6 m, 1e-9 for the nil test) was chosen after the first run showed the solver's stopping noise (up to 8e-4 rad per joint at rest). They are constants in `puppet.py`.

# Part B. Version 4 (report of 8 December, corrected)

The text below is the v4 report with the corrections of the review's section 9. Numbers are those of the v4 run (`..4esults\`). The files `results3_*` and `results4_*` of this folder are re-runs of the v3 and v4 code with the 4.1 `rig_tests.py` (same starts as 4.1); the 327 starts of the v4 run give the same v3 and v4 numbers there. Section numbers in Part B (B1 to B9) are the v4 report's sections 1 to 9; the references to "section N" inside it mean B-N.

## B1. What was changed, in one paragraph

Only the write-back from the puppet into the rig's controls changed (`code/puppet.py`, plus small edits in `check_map.py`, `puppet_tests.py`, `rig_tests.py`, and a comment and the default work folder in `run_kit.sh` and `run_bfa.sh`; the last correction is from the review). The solver is the v3 solver: `code/solver/` is identical file for file (`diff` shows no difference in `skel_gen.py`, `solve_gen.py`, `ORIGIN.txt`). Every changed line in `puppet.py` carries a `V4` comment. `code/FREEZE.txt` lists the 23 files and their sha256; the result files record the sha256 of the `puppet.py` and `rig_tests.py` they ran with, and they match `FREEZE.txt`.

## B2. How the comparison was made

- v3 and v4 side by side with the same `rig_tests.py` (the v4 one, which has the new starts) and the same map. Only the puppet code differs: `PUPPET_CODE` points at `v3/code` for the v3 runs (`run_t.sh`, `run_h.sh`, `run_ref4.sh` in this folder). So the starts are identical.
- Rig-level tests: 327 starts (171 that v3 already had, 156 new), 22 zero-length drags per start (one per puppet joint) for `touch`, and a real hand drag and hips drag per start for `pinned`.
- "Touch" = press and release with no mouse movement. The pose and the mesh must not change. Units: mm on the evaluated mesh (max vertex move), mm or degrees on the control channels.
- `v4` = default code. `v4L` = the same code with the optional `live_lengths` switched on (`PUPPET_LIVE_LENGTHS=1`).
- Result files: `results/<run>/…json`; the numbers below name the file. `results/SUMMARY_V3_V4.json` collects them (made by `tools/summarize4.py`). `results/KIT_COMPARE_V3_V4.json` compares the whole frozen kits (`kit_v3/`, `kit_v4/`).
- Not cited anywhere: `_exploratory/` holds earlier runs made while the code was still changing (kept so that the history is visible; its numbers are not used except where the text says so).

## B3. Summary

| Defect | v3 | v4 | Status |
|---|---|---|---|
| 5.1 location of FK controls zeroed (touch, 18 starts, 30 to 50 mm) | mesh 51.61 mm, control moved 50.00 mm | mesh 0.0001 mm, control 0.000 mm | fixed on Rigify (see F1b below) |
| 5.2 body control rotation reset (touch, 8 starts, 30 and 90 deg) | mesh 30.05 mm, control moved 261.75 mm and turned 90.00 deg | mesh 0.001 mm, 0.000 mm, 0.000 deg | fixed on Rigify |
| 5.3 Euler continuity (6 starts, key at 200 deg, frames 1 to 21) | mesh 1692.9 mm, turn per frame 29.6 to 77.0 deg | mesh 0.001 mm, 29.6 deg (the curve itself) | fixed on Rigify |
| 5.3 quaternion sign, at key frames (80 starts: 72 limb and spine controls, 4 torso, 4 hips). Between keys: see section B | torso 1924.1 to 2584.1 mm (4 starts); the 72 others 0.0023 mm or less; hips 221.17 mm (a limit clamp, not the sign) | torso 0.0 mm; the 72 others 0.0015 mm or less; hips 0.001 mm | fixed at key frames on Rigify. A touch between keys rewrote the quaternion at length 1 and changed the neighbouring frames (review: 17.78 mm; this run's own start 279.5 mm); corrected in 4.1 |
| 5.6 gain 2 (made in memory, head control) | children predicted 22.92 deg off; touch 21.55 mm | 0.016 deg; touch 0.0001 mm | fixed for the touch and the prediction. A real drag gives the same head-joint miss in both versions (9.03 mm here), but from a head turned about another axis the head's direction differs from the puppet's by 15.7 to 24.7 mm at the head tip in v4 (55.7 to 161.7 mm in v3; review). The gain is applied about the change's own axis, which is exact only for turns about one axis |
| 5.11 flipped limb (write mode `ik` from FK, `fk` from IK) | 75.6 / 103.2 mm rig / mesh (worst start) | 75.6 / 103.2 mm | not improved. The literal relative write on the rig's own matrices is worse (1090.7 / 1117.1 mm) |
| 5.10 read bone | check refuses an ORG bone (16 problems, stops) | check accepts `read`; arm twist error 17.17 deg becomes below 0.5 deg with ORG bones read | implemented and checked on Rigify |
| 5.7 lengths read at press | scale along bone: pinned feet move 20.05 mm, touch 20.03 mm | default (off): touch 0.096 mm, pinned 13.98 mm; on: touch 0.096 mm, pinned 0.34 mm | optional, off by default (it makes 4 starts worse when on) |
| All 327 starts, worst touch | 221.17 mm; 31 starts over 1 mm | 0.096 mm; 0 starts over 1 mm, all touched at one frame (keyed touches between keys and axis-angle controls were not covered and failed: review 17.78 and 1346.7 mm; corrected in 4.1) | |

## B4. Per defect

### a. Location of FK controls zeroed (5.1)

- Changed: `Rig.write` (`puppet.py`). A control written by rotation now keeps the location it has (`B[:3,3] = pb.location`) instead of getting zero.
- F1b (an addition not on the task list, found because it was needed): after the change above one start was still 19.99 mm off (`fkloc|spine_fk.001|up|40mm`) and the hips control keyed 200 deg stayed 221.17 mm off. Cause: the body control keeps the puppet's anchor joint (`spine2`) on the puppet's position, and the puppet cannot hold a location offset of an FK control, so the body control moved to remove the difference. Fix: `capture_base` stores the difference between the rig's anchor and the puppet's anchor at press, and `translate_residual` keeps it. Files: `Rig.capture_base`, `Rig.translate_residual`. F1b acts only when the map's translate anchor is not the puppet's root joint. On all four other engine maps the anchor is the root (`hips`), the offset is always 0 and F1b changes nothing there (review, section 8). The run without this fix is `_exploratory/pre_anchor_fix/results/v4_touch/touch_rig_touch.json` (fk_loc worst mesh 19.99 mm, hips keyed 200 deg 221.17 mm, unwritten body controls 89.19 mm, scale along the bone 20.03 mm).
- Test: `touch`, group `fk_loc`. A written FK control with a free location axis is moved 30, 40 or 50 mm (directions front, up, side in turn), then all 22 joints are grabbed with no movement. 18 starts.
- Before: worst mesh 51.61 mm, worst control move 50.00 mm (`results/v3_touch/touch_rig_touch.json`, group `fk_loc`). After: 0.0001 mm and 0.000 mm (`results/v4_touch/…`).
- Real drags (hand and hips) from the same starts (`pinned`, group `fk_loc`): pinned part moved 30.0 mm and dragged joint missed by 40.0 mm in v3; 0.99 mm and 2.9 mm in v4. The puppet cannot hold a location offset, so a drag that turns the offset's parent misses by about the turn times the offset (review: 8.6 mm for a 36 mm upper-arm offset, v3 36.4 mm) (`results/v3_pinned`, `results/v4_pinned`).
- Side effect, measured: the "unwritten control" starts (a tweak, hips or chest control moved by hand, 12 starts) go from 89.19 mm to 0.001 mm on touch, and the memory test's "unlisted body control moved 0.2 m" edits go from 213.44 mm and 42.24 mm to 0.000 mm (`kit_v3/results/memory_rig_memory.json`, `kit_v4/results/memory_rig_memory.json`). The remembered pose is still used in the same 3 edits in both versions (the three property edits `neck_follow`, `head_follow`, `torso_parent`): that finding (5.14) is not fixed, only its effect on a touch.

### b. Body control rotation reset (5.2)

- Changed: `Rig.write`. The `translate` control and pole controls keep their basis rotation (`Ra = rb @ current basis rotation`) instead of getting the base rotation.
- Test: `touch`, group `body_turn`: the `torso` control turned 30 and 90 deg about each of its three axes (FK), and about the axis nearest to up in IK. 8 starts.
- Before: mesh 30.05 mm, control move 261.75 mm, control turn 90.00 deg. After: 0.001 mm, 0.000 mm, 0.000 deg. Pole controls: a pole turned 30 deg lost 30.00 deg in v3 (group `pole_turn`, 12 starts); 0.00 deg in v4. Pole control location jumps (`worst_pole_move_mm`): 0.001 mm in both; no pole jump was seen on this rig in either version.
- Not fixed: a hips drag after the torso was turned 90 deg in IK misses by 89.2 mm in both versions (`body_turn_ik|torso|Z|90`). Cause (review): the puppet's joint limits; the same kind of start with all limits opened gives 1.4 mm (review start: clamp 49.4 deg at the ankle; v4 report had said 160 deg).

### c. Euler and quaternion continuity (5.3)

- Changed: `Rig._set_basis` (Euler: `to_euler(mode, current euler)`; quaternion: negate if the dot product with the current value is negative; axis-angle: axis sign only, which was wrong: see section B) and `Rig.make_continuous`, called by `Rig.key_controls` before a key is inserted (Euler turns shifted by whole turns to the value of the existing curve at that frame; quaternion sign fitted to the curve at that frame; no curve, no change).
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

## B5. The wider touch test (findings section 6)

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

## B6. Whole kit, regression check

The whole kit (`run_kit.sh`, 22 steps, no Traceback in any log) ran for v3 (`kit_v3/`) and v4 (`kit_v4/`) on the same rig and map. `tools/compare_kits.py` compares every result file leaf by leaf (timings ignored): `results/KIT_COMPARE_V3_V4.json`.

- Identical (0 leaves differ): drift (crouch, rest, magnet), quality, stretch, magnet, heavy cost.
- Within 0.01 mm on the pinned and fit rows that matter: map check (IK fit as found 12.4331 against 12.4311 mm), the puppet-keyed `keep` case (frames 5, 11, 16: 43.41 against 43.41 mm), drift through the rig (remembered hand 83.50 against 83.49 mm, foot 16.07 against 16.07 mm).
- Foot hold (`t4_foot_hold`): FK slip 18.99 mm in both; retimed 19.05 mm in both; keys made by the puppet 0.038 mm in both; IK as found 0.147 mm in both. FK fit: joint max 0.0022 mm (v3) and 0.0017 mm (v4); IK fit as found 28.29 mm in both (the IK stretch, not touched).
- Different: memory (worst rig move after an unlisted body control was moved: 213.44 mm in v3, 0.0005 mm in v4); the v2 touch rows `touch_fk.json` and `touch_ik.json` change by 0.01 mm or less; fit iteration counts (`updates_run`) are fewer in v4 for some IK-stretch-off rows (9 to 4); `t3_roundtrip` and `r3_writer` differ in small amounts (largest change in the Child Of writer check: 3173.34 to 3176.42 mm in a row of the old v1 writer comparison; the v2 writer rows moved by 0.002 mm).

## B7. What got worse

1. With `live_lengths` on (`v4L`): 4 starts get worse on a hips drag (pinned part moved 3.18 to 44.70 mm, 1.14 to 74.28 mm, each on both sides). It is off by default for that reason.
2. Default v4: 2 rows get worse on a real hand drag: `keyed180|spine_fk|+oblique|quat` dragged joint miss 172.3 to 181.7 mm, and `keyed180|spine_fk|-oblique|quat` 122.6 to 148.5 mm. The start is the hips control turned 200 deg, beyond the puppet's limits (clamp 114.6 deg). The pinned parts on those two starts are better (173.42 to 0.01 mm, 157.42 to 0.03 mm). Cause (review, isolated): with the anchor offset forced to zero v4 gives the v3 numbers to 0.1 mm; with the puppet's limits opened both versions miss by 0.0 to 0.4 mm except where the puppet itself cannot reach. The clamped read is the cause and F1b changes the direction of the error: on the review's own starts 3 of 8 hand drags got worse (up to 29.3 mm) and 5 got better (up to 61.1 mm); the pinned feet went from 169 to 189 mm to 0.0 to 17.0 mm.
3. No touch start of the kit is worse in v4 (327 starts, tolerance 0.01 mm). On the review's keyed axis-angle start a touch between keys is worse in v4 (947.4 to 1295.2 mm, review; this run's own axis-angle start 999.3 to 1203.8 mm, `results/v3_touchkeys`, `results/v4_touchkeys`). Corrected in 4.1.
4. Flipped limbs: no change, and the literal variant is much worse (e), so it is not the default.

## B8. What was left alone, and what was not tested

Left as the task said, not touched: drift over repeated drags, targets beyond reach, the IK target gap, blended IK/FK switches. Their numbers did not change in the kit comparison (drift files identical, `magnet` identical).

Not fixed although seen in the pinned test (same numbers in v3 and v4):
- A read clamped by the puppet's limits (5.8, 5.9): starts with a control beyond a limit still leave the pinned part moved (the group `fk_turn` hips drag: pinned 23.43 mm and miss 88.83 mm in both; `body_turn_ik|torso|Z|90` 89.2 mm miss; keyed 200 deg shin control, hips drag: pinned part moved 372.74 mm in both; `combined` starts 30.02 mm). Rows with pinned part moved over 1 mm: 61 of 654 (v3), 33 of 654 (v4).
- Starts within the puppet's limits (clamp 2 deg or less, 352 rows): worst pinned part moved 89.19 mm (v3), 13.98 mm (v4).
- The remembered pose is still used after the same 3 property edits in both versions.

Not tested at all:
- Any rig other than the Rigify light biped. No claim about Mixamo, Auto-Rig Pro, CloudRig or Rig Creator.
- A window run, the modal operator (`drag_op.py`, unchanged; it flips switches after the press, which is the order the flip test copies), undo, or the animation keying with Auto Key on.
- (v4 text, wrong, kept for the record) "Axis-angle rotation mode: the code path exists; no Rigify control uses it." Correction from the review: axis-angle was not fixed in v4. `_set_basis` kept the axis sign but made the angle negative, and `make_continuous` skipped axis-angle. A key at 240 deg was rewritten as -120 deg and the part spun between keys (review: 1346.7 mm in v3 and v4; 1295.2 mm against 947.4 mm in v3 when touched between keys). Any Rigify control can be switched to axis-angle by the animator. Fixed in 4.1.
- Controls with a real gain, the body control with a constraint parent, non-uniform scale, a `read` bone on other engines, blended switches.
- `rig_tests.py drift/magnet/rigdrift` through the new write on other starts: they ran in the kit and match v3, no more.

## B9. Files

- `code/` (frozen, `FREEZE.txt`), `code/maps/` (the v3 map, the v2 map, and three test maps: `…__readorg.json`, `…__orgbone_noread_test.json`, `…__gain2_test.json`).
- `MAP_GUIDE.md`, `TEST_INSTRUCTIONS.md` (for the testers of other rigs).
- `run_t.sh`, `run_h.sh`, `run_ref4.sh`, `run_wave1.sh`, `run_wave2.sh`, `run_wave3.sh`, `ref_scripts/` (`t_flip.py`, `t_gain.py`, `rvc.py`, `t_touch.py`, `inspect_cons.py`), `tools/` (`summarize4.py`, `compare_kits.py`).
- `results/` (JSON, one folder per run), `logs/`, `kit_v3/`, `kit_v4/`, `tmp/`, `_exploratory/`.
- Logs of the runs: `logs/<run>.log`. A line `exit 0 <run>` in `logs/wave1.txt`, `wave2.txt`, `wave3.txt`. Wave 1 and wave 2 ran the v3 side and a first v4 side; the v4 side was run again in wave 3 after F1b (the first v4 side is in `_exploratory/pre_anchor_fix/`).
