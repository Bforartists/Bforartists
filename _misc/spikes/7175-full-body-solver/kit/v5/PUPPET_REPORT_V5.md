# Puppet kit version 5: write-back fixes (stage 1) and a new solver (stage 2)

Work folder: `<work>/kit/v5\`. Earlier kits (v3, v4, 4.1) are untouched. Headless Bforartists only (`-b --factory-startup`, a fresh user-resources folder per run, no autoexec, no window). Units: mm and degrees. All numbers in this report were measured in this run; each has its result file under `results\`.

Code: `code_stage1\` (stage 1, frozen; `puppet.py` sha256 a1fee34829fbd1db; solver byte for byte the v3 solver) and `code\` (final; `puppet.py` 13c8e7767b6ec2d4, `solver\solve_puppet.py` 7585cff29d2613d6). Both have `FREEZE.txt` (sha256 of every file). Every line of `code\` that differs from 4.1 (or, for `solve_puppet.py`, from the v3 `solve_gen.py`) carries the marker `V5` (`scripts\v5marks.py code` finds 0 unmarked changed lines). Stage 1 lines carry a V5 comment at the first line of each change (block level); the per-line marking was done on the final code. Stage 1 results record the stage 1 hash, stage 2 results the final hash. Running the stage 1 tests with the final code and the default solver gives the same numbers (`results\KIT_COMPARE_v5_final.json`: 0 numbers differ in all 13 tests).

# 1. Overview (one paragraph)

Stage 1 changes only how the kit writes into the rig's controls and fixes what the five reviews of 4.1 found. A control that a constraint overrides is no longer written (CloudRig map T, stored IK spine: the same hand drag missed by 85.93 mm in 4.1 and by 6.68 mm in v5, for every number of mouse moves); quaternion keys keep their length (Rig Creator body control keyed 0 to 330 and 0 to 400 degrees: 1522 and 1346 mm off a careful hand key in 4.1, 0.011 mm in v5); a press that does not move writes and keys nothing; a control with no animation no longer holds the new pose on every frame (61.7 mm at frames beyond the neighbouring keys in 4.1, 0.0 mm in v5); the kit's own tests no longer crash and test quaternion keys really past 180 degrees. Not everything is solved: a 0.1 mm drag still changes 7 controls (4.1: 7), a quaternion curve that turns exactly 360 degrees still fails, and a few small cases are worse (section 7). Stage 2 adds a second, selectable solver, preset `puppet` (limbs first, trunk only for what the limb cannot reach, free parts held softly by their mass), four switches per joint (PIN location, PIN rotation, LOCK stop, LOCK rotation, also at a point along a bone) and authored pins and locks in the map and in the drag session; the old solver stays the default. Measured through the real rig write-back on the Rigify light biped and on the plain biped, `puppet` moves the free body parts much less in most pulls (Rigify S1: 294 mm against 897 mm) at the same target miss, holds the pins as well as the old solver, and costs time: 28 ms per step (median) against 13 ms, worst 92 ms against 25 ms (Rigify). Its known side effects show up as predicted: free arms float when the body drops (N10), and with nothing pinned the body leans instead of swinging the legs.

# 2. What an animator sees (artist level)

## 2.1 Stage 1: before and after

- **Rig with an IK spine that a constraint drives (CloudRig, the file's own state).** Before (4.1): pulling a hand threw it 22 to 208 mm off, a different amount for every mouse speed, and 1 mm pulls threw it 233 mm; switching the spine to FK afterwards snapped the chest by up to 177 degrees. After: the hand misses by the same 6.68 mm at every speed, 1 mm pulls miss by 0.0005 mm, the chest does not move when the spine is switched to FK (0.0 degrees; 6.9 degrees only when the switch sits half way). The spine controls the IK spine hides are left alone and listed.
- **Keys that turn a bone more than a half turn (Rig Creator body control, arm controls).** Before: a drag between two keys 330 or 400 degrees apart spun the body or arm and moved the mesh 1522 mm at other frames. After: the animation stays as the animator keyed it (0.011 mm). Exactly 360 degrees between two keys is still broken.
- **A click without moving.** Before (v3): 227 keys on every control; 4.1: nothing, but a 0.001 mm press could still key one control. After: nothing, in every case measured. A 0.1 mm drag still keys 7 controls (median), because the spine reacts to even 0.1 mm of hand movement.
- **Dragging a limb that has no keys while the rest is animated.** Before: the limb stayed in the dragged pose on all frames (up to 61.7 mm at frames outside the neighbouring keys). After: it goes back to its old pose at the neighbouring keys (0.0 mm). The cost is two more keys per control.
- **Test tool.** The kit's key test crashed on four rigs; it now runs on all five and really tests keys past 180 degrees. `check` warns when a control is overridden and tests every switch state.

## 2.2 Stage 2: per scenario (old solver against `puppet`, through the rig)

Pictures: `pictures\<rig>_<scenario>.png`, rig = `rigify` (Rigify light biped, through its control rig) or `plain` (plain biped, auto map). One sheet per scenario, old solver left, `puppet` right (two targets when the scenario has several); pale ghost = before, solid = after; markers and legend on each sheet; numbers under each column. "Free parts" = the largest move of any joint that is not the dragged limb and not pinned (mm, measured on the rig after the drag).

- **S1** (pin hips; pull the right hand up and forward). Rigify: free parts 897 mm -> 294 mm, target miss 181.4 -> 184.5 mm, pins moved 0.94 -> 0.94 mm. Plain: free parts 704 mm -> 374 mm, target miss 40.8 -> 41.7 mm, pins moved 0.41 -> 0.40 mm. Pictures `rigify_S1.png`, `plain_S1.png`.
- **S2** (pin hips and head; pull the right hand). Rigify: free parts 92 mm -> 25 mm, target miss 250.5 -> 249.6 mm, pins moved 1.97 -> 2.06 mm. Plain: free parts 212 mm -> 40 mm, target miss 234.0 -> 234.0 mm, pins moved 3.13 -> 3.13 mm. Pictures `rigify_S2.png`, `plain_S2.png`.
- **S3** (pin both shoulders; sweep the right hand). Rigify: free parts 93 mm -> 0 mm, target miss 0.8 -> 0.8 mm, pins moved 0.03 -> 0.00 mm. Plain: free parts 146 mm -> 0 mm, target miss 0.7 -> 0.7 mm, pins moved 0.02 -> 0.00 mm. Pictures `rigify_S3.png`, `plain_S3.png`. Only the arm moves; nothing else (0 mm).
- **S4** (pin the right elbow; place the hand around it). Rigify: free parts 768 mm -> 227 mm, target miss 21.0 -> 5.4 mm, pins moved 0.39 -> 0.10 mm. Plain: free parts 1011 mm -> 70 mm, target miss 1.7 -> 1.5 mm, pins moved 0.02 -> 0.02 mm. Pictures `rigify_S4.png`, `plain_S4.png`.
- **S5** (pin hands and feet; drag hips, chest, shoulder). Rigify: free parts 205 mm -> 203 mm, target miss 95.9 -> 95.9 mm, pins moved 1.02 -> 1.01 mm. Plain: free parts 205 mm -> 202 mm, target miss 95.9 -> 95.9 mm, pins moved 1.04 -> 1.04 mm. Pictures `rigify_S5.png`, `plain_S5.png`. Both solvers give the same weight shift; the three targets that cannot be reached with hands and feet fixed are missed by both.
- **S6** (nothing pinned; pull the right hand). Rigify: free parts 919 mm -> 286 mm, target miss 16.5 -> 4.6 mm, pins moved 0.00 -> 0.00 mm. Plain: free parts 621 mm -> 278 mm, target miss 1.0 -> 3.2 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_S6.png`, `plain_S6.png`. The body leans instead of swinging on its hips.
- **S7** (pin the left foot; pull the right foot up and forward). Rigify: free parts 10 mm -> 0 mm, target miss 0.7 -> 0.7 mm, pins moved 0.01 -> 0.00 mm. Plain: free parts 409 mm -> 0 mm, target miss 0.6 -> 0.7 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_S7.png`, `plain_S7.png`. Only the leg moves.
- **S8** (sequence of five drags, each from the pose the last one left). Rigify: free parts 992 mm -> 108 mm, target miss 230.9 -> 121.2 mm, pins moved 31.39 -> 0.10 mm. Plain: free parts 1070 mm -> 114 mm, target miss 1.4 -> 1.6 mm, pins moved 0.03 -> 0.02 mm. Pictures `rigify_S8.png`, `plain_S8.png`.
- **N1** (feet pinned; right hand down to knee height). Rigify: free parts 758 mm -> 277 mm, target miss 0.2 -> 2.5 mm, pins moved 0.00 -> 0.00 mm. Plain: free parts 664 mm -> 252 mm, target miss 0.1 -> 1.9 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_N1.png`, `plain_N1.png`.
- **N2** (feet pinned; right hand overhead). Rigify: free parts 401 mm -> 0 mm, target miss 0.0 -> 0.6 mm, pins moved 0.01 -> 0.00 mm. Plain: free parts 371 mm -> 0 mm, target miss 0.0 -> 0.3 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_N2.png`, `plain_N2.png`.
- **N3** (feet and left hand pinned; right hand forward and in). Rigify: free parts 332 mm -> 0 mm, target miss 0.4 -> 0.6 mm, pins moved 0.00 -> 0.00 mm. Plain: free parts 395 mm -> 0 mm, target miss 0.3 -> 0.6 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_N3.png`, `plain_N3.png`.
- **N4** (hips pinned; head top forward). Rigify: free parts 99 mm -> 98 mm, target miss 35.2 -> 35.2 mm, pins moved 0.35 -> 0.35 mm. Plain: free parts 98 mm -> 95 mm, target miss 30.1 -> 30.1 mm, pins moved 0.30 -> 0.30 mm. Pictures `rigify_N4.png`, `plain_N4.png`.
- **N5** (nothing pinned; left foot kick). Rigify: free parts 7 mm -> 0 mm, target miss 0.7 -> 0.8 mm, pins moved 0.00 -> 0.00 mm. Plain: free parts 677 mm -> 0 mm, target miss 0.6 -> 0.8 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_N5.png`, `plain_N5.png`. Only the kicking leg moves.
- **N6** (feet pinned; chest back and down). Rigify: free parts 131 mm -> 142 mm, target miss 13.7 -> 3.3 mm, pins moved 0.00 -> 0.01 mm. Plain: free parts 161 mm -> 143 mm, target miss 2.3 -> 1.8 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_N6.png`, `plain_N6.png`.
- **N7** (feet and right hand pinned; hips back). Rigify: free parts 249 mm -> 147 mm, target miss 9.5 -> 10.0 mm, pins moved 0.02 -> 0.02 mm. Plain: free parts 234 mm -> 147 mm, target miss 9.5 -> 10.0 mm, pins moved 0.02 -> 0.03 mm. Pictures `rigify_N7.png`, `plain_N7.png`.
- **N8** (head pinned; hips forward). Rigify: free parts 146 mm -> 145 mm, target miss 17.1 -> 17.2 mm, pins moved 0.17 -> 0.17 mm. Plain: free parts 147 mm -> 146 mm, target miss 15.1 -> 15.2 mm, pins moved 0.15 -> 0.15 mm. Pictures `rigify_N8.png`, `plain_N8.png`.
- **N9** (feet pinned; left hand across to the right knee). Rigify: free parts 1003 mm -> 307 mm, target miss 8.7 -> 2.9 mm, pins moved 0.00 -> 0.00 mm. Plain: free parts 1083 mm -> 281 mm, target miss 0.2 -> 2.0 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_N9.png`, `plain_N9.png`.
- **N10** (nothing pinned; hips down 300 mm). Rigify: free parts 300 mm -> 294 mm, target miss 0.0 -> 7.8 mm, pins moved 0.00 -> 0.00 mm. Plain: free parts 300 mm -> 294 mm, target miss 0.0 -> 7.9 mm, pins moved 0.00 -> 0.00 mm. Pictures `rigify_N10.png`, `plain_N10.png`. The body drops with the hips; the free arms stay behind (floating): see 4.5.

## 2.3 Locks and pins: what each switch does (pictures `<rig>_E1..E5`, `E2b`, `E4b`)

- **Hold the wrist's angle while the elbow is dragged (E1).** PIN rotation on the wrist keeps the hand pointing the same way in the room (it changes the pose by 54 (old) and 56 (puppet) mm on Rigify). A lock on the wrist changes nothing here, in both solvers (the dragged limb is rigid by design). PIN rotation works without a position pin on the same joint.
- **Lock the neck and sweep the body (E2, E2b).** In the old solver the head already rides rigidly, so a lock changes nothing (0 mm). In `puppet` the head lags unless you lock it: LOCK rotation + stop on the neck changes the pose by 102 (Rigify) and 126 (plain) mm (E2) and 75 (Rigify) and 85 (plain) mm (E2b) against no lock.
- **Lock the shoulder so only the arm works (E3).** Old solver: LOCK stop changes the pose by 502 mm (the body no longer helps). `puppet`: 150 mm; in-reach targets already move only the arm without any lock.
- **Pin a foot by location so it can roll (E4, E4b).** A pin on the ankle point lets the foot pivot about the ankle. A pin on the ball of the foot (the toe joint, or the point at t=1 on the ankle bone: both give the same result, miss 14.6 mm both ways on Rigify with the old solver) gives the roll an animator means. On Rigify the foot's hinge limits stop the roll: miss 14.6 mm.
- **Pull the locked part itself (E5).** Pulling the top of the head with the neck locked keeps the neck straight and moves the body instead.

# 3. Stage 1 in detail


Code: `code_stage1\puppet.py` (`Rig.write`, `Rig.capture_base`, `Rig.replace_info`, `Rig.settle`, `Rig._set_basis`, `Rig.key_controls`, `DragSession.release`, `Rig.plan`), `code_stage1\rig_tests.py`, `code_stage1\check_map.py`. The solver files (`solver\solve_gen.py`, `solver\skel_gen.py`) are byte for byte the v3 files (`diff -rq` against the v3 and 4.1 solver folders is silent; `FREEZE.txt` has 23 lines, all OK). Every number in this section ran on the stage 1 code (result files record `puppet.py` sha256 a1fee34829fbd1db). "v3 / 4.1 / v5" means the frozen v3 kit, the frozen 4.1 kit and v5 stage 1, on the same start and the same test script.

### 3.1 (a) A control a constraint overrides is not written

What 4.1 did: `Rig.write` took the constraint effect from the last update at every move (`_constraint_effect`, called at every write). For a control that a Copy Transforms constraint fully replaces, that effect absorbs the basis written on the previous move, so the change since press was counted again at every move and a gain above 1 grew it (CloudRig `FK-Spine`, `FK-Chest`, gain 2, stored IK spine state).

What v5 does:

- `Rig.replace_info(c)` finds which channels of control `c` a constraint replaces and how much, from the constraint's type, mix mode, axes and influence, not from names. Types: Copy Transforms (mix mode Replace), Copy Rotation (Replace, all three axes), Copy Location (no offset, all three axes), Track To, Damped Track, Locked Track, Stretch To, IK. The influences of several constraints combine as 1 - product(1 - influence).
- At press (`capture_base`) the replacement is stored for every control the session writes. A control that is fully replaced (influence 0.999 or more) in a channel the item writes is skipped in `write` (no write, no key); its evaluated matrix is what its children follow. It is listed in `fit()["overridden"]` and in the release result (`session.overridden`).
- A partly replaced control gets its constraint effect once, at press, not after every update. The gain is applied to the change since press (this was already so since v4).

| map | case | v3 / 4.1 / v5 (mm unless stated) |
|---|---|---|
| T | hand 0.06 H from rest, IK spine | 7.87 / 85.93 / 6.68 |
| T | hand 1 mm / 2 mm, IK spine | 0.00060, 0.001 / 232.964, 76.181 / 0.00055, 0.001 |
| T | worst miss, 192 drags | 376.6 / 860.9 / 45.5 |
| T | worst hand miss, IK-spine starts | 250.1 / 860.9 / 45.3 |
| T | drags with miss over 20 mm (of 192) | 48 / 40 / 9 |
| T | same drag in 1/2/5/10/20/40 moves (ik_rest, hand 0.06 H) | 7.87/7.87/7.87/7.87/7.87/7.87 ; 208.45/21.69/193.25/165.45/85.93/134.52 ; 6.68/6.68/6.68/6.68/6.68/6.68 |
| T | chest turn after the spine is switched to FK (5 starts, worst) | 155.5 / 177.3 / 6.9 deg |
| T | chest, neck, head, shoulder points after that switch (worst) | 817.2 / 705.7 / 56.6 |
| T | keyed animation (anim): worst miss; frames outside the neighbouring keys | 3.1, 89.7 ; 233.0, 0.006 ; 2.3, 0.007 |
| T | keyed switch (switch): worst miss; frames outside the neighbouring keys | 283.8, 89.7 ; 233.0, 45.4 ; 2.3, 1.8 |
| T | keys past 180 deg (k180): worst miss; largest turn between frames (deg) | 40.4, 177.6 ; 1031.5, 166.8 ; 35.4, 108.8 |
| LIKOR | hand 0.06 H from rest, IK spine | 0.03 / 0.03 / 0.03 |
| LIKOR | hand 1 mm / 2 mm, IK spine | 0.00060, 0.001 / 0.00060, 0.001 / 0.00055, 0.001 |
| LIKOR | worst miss, 192 drags | 219.8 / 45.6 / 45.6 |
| LIKOR | worst hand miss, IK-spine starts | 26.5 / 26.5 / 26.5 |
| LIKOR | drags with miss over 20 mm (of 192) | 26 / 8 / 8 |
| LIKOR | same drag in 1/2/5/10/20/40 moves (ik_rest, hand 0.06 H) | 0.03/0.03/0.03/0.03/0.03/0.03 ; 0.03/0.03/0.03/0.03/0.03/0.03 ; 0.03/0.03/0.03/0.03/0.03/0.03 |
| LIKOR | chest turn after the spine is switched to FK (5 starts, worst) | 26.2 / 13.8 / 6.9 deg |
| LIKOR | chest, neck, head, shoulder points after that switch (worst) | 324.8 / 85.1 / 54.7 |
| LIKOR | keyed animation (anim): worst miss; frames outside the neighbouring keys | 0.028, 91.4 ; 0.023, 19.2 ; 0.023, 19.2 |
| LIKOR | keyed switch (switch): worst miss; frames outside the neighbouring keys | 0.028, 91.4 ; 0.023, 19.1 ; 0.023, 19.1 |
| LIKOR | keys past 180 deg (k180): worst miss; largest turn between frames (deg) | 1.1, 178.2 ; 0.098, 108.7 ; 0.098, 108.7 |


Files: `results\cloudrig\<test>_<v3|v4_1|v5>_<T|LIKOR>b.json` (tests regress, moves, hidden, anim, switch, k180; `moves_*_Tm.json` is the first run of the move split), summary `results\SUMMARY_CLOUDRIG_STAGE1.json`. The harness is the CloudRig review's own `rv.py`, copied as `scripts\rv_cloud.py` (it takes the code folder as an argument), on a byte copy of `cloudrig__biped_light.blend` (sha256 0455dcb3a8466322...).

Reading the table:

- The same 107 mm hand drag, split into 1, 2, 5, 10, 20, 40 moves, gives the same miss for every split in v3 (7.87 mm) and in v5 (6.68 mm). In 4.1 it was between 21.69 and 208.45 mm. The 1.2 mm between v3 and v5 is the spine the tool no longer writes in the stored IK state (the IK spine decides there).
- For the overridden controls with influence 1 the hidden basis turn after a drag was up to 179.4 / 177.5 / 0.0 deg (v3 / 4.1 / v5; 160 control writes in 192 drags; `results\cloudrig\regress_*_Tb.json`, key `overridden_written`). With influence below 1 (switch in between) v5 still writes the control: up to 7.1 deg (v3 178.0).
- Switching the spine to FK after a drag in the IK state: the chest turn is 0.0 deg in v5 on four of five starts and 6.9 deg on the in-between start (`mid05_both`, partial influence), against up to 155.5 deg (v3) and 177.3 deg (4.1).
- Map T cannot write the IK spine at all. The overridden controls are now reported, not written, and the animator's IK spine is not touched. The 45.5 mm worst miss in v5 is the IK hand target that is out of reach after a body turn (documented, not fixed).
- Map LIKOR: v5 equals 4.1 except four rows at the in-between switch value 0.5 (`mid05_rest`), where v5 is up to 1.6 mm worse (section 7).
- Rows of the 192 where v5 is worse than v3 by more than 0.5 mm: map T 3 (largest 1.05 mm), map LIKOR 4 (largest 1.63 mm). Better than v3 by more than 0.5 mm: map T 77, map LIKOR 22. Against 4.1: map T worse 0, better 40; map LIKOR worse 4, better 0.

The kit's `check` now warns about this (item e): `results\cloudT_v5_check\check_map.json` lists `FK-Chest` and `FK-Spine` as overridden in the stored state; 4.1's check said nothing about it (`results\cloudT_v4_1_check\`).

### 3.2 (b) Quaternion keys

Change (`Rig._set_basis`): the stored length is kept whenever it is above 1e-6 (4.1: only between 0.2 and 5). The body control (`translate` item) and the poles are never written in the rotation channel (`write` passes `rot=False` to `_set_basis`; before, their rotation was renormalised and written on every move). A control written by rotation keeps its location channel untouched (`loc=False`).

Test: `rig_tests.py quatkeys` (new): a written quaternion control keyed 0 and D degrees at frames 1 and 21, every other written control keyed too (so no new curve is made), a real hand drag at frame 11 (also 8 and 14), the tool's key step; then every frame 1..21 is compared with a careful hand key (the tool's rotation with the length the curve had and the sign nearest to the curve, keyed by plain `keyframe_insert`). The keys are built from the four quaternion numbers (cos(D/2), sin(D/2) * axis). The 4.1 tests built them with `mathutils.Quaternion(axis, angle)`, so no key was really past 180 degrees; the V5 `touchkeys` result files record `key_check` (the stored w at the five keys is 1.0, 0.5, -0.5, -1.0, -0.5: the keys 240, 360 and 480 degrees really are past 180 degrees).

| control | keys 0 to D degrees | curve length at frame 11 | key length the tool wrote: v3 / 4.1 / v5 | mesh off the careful hand key, all frames 1..21 (mm): v3 / 4.1 / v5 |
|---|---|---|---|---|
| Rigify upper arm (arm control) | 180 | 0.707 | 1.000 / 0.707 / 0.707 | 114.492 / 0.001 / 0.001 |
| Rigify upper arm (arm control) | 270 | 0.383 | 1.000 / 0.383 / 0.383 | 489.361 / 0.001 / 0.001 |
| Rigify upper arm (arm control) | 300 | 0.259 | 1.000 / 0.259 / 0.259 | 652.231 / 0.001 / 0.001 |
| Rigify upper arm (arm control) | 330 | 0.131 | 1.000 / 1.000 / 0.131 | 878.515 / 878.515 / 0.001 |
| Rigify upper arm (arm control) | 360 | 0.000 | 1.000 / 1.000 / 1.000 | 772.286 / 772.286 / 772.286 |
| Rigify upper arm (arm control) | 400 | 0.174 | 1.000 / 1.000 / 0.174 | 786.510 / 786.510 / 0.001 |
| Rigify upper arm (arm control) | 420 | 0.259 | 1.000 / 0.259 / 0.259 | 649.122 / 0.001 / 0.001 |
| Rig Creator upper arm | 180 | 0.707 | 1.000 / 0.707 / 0.707 | 114.288 / 0.007 / 0.007 |
| Rig Creator upper arm | 270 | 0.383 | 1.000 / 0.383 / 0.383 | 491.894 / 0.005 / 0.005 |
| Rig Creator upper arm | 300 | 0.259 | 1.000 / 0.259 / 0.259 | 657.585 / 0.008 / 0.008 |
| Rig Creator upper arm | 330 | 0.131 | 1.000 / 1.000 / 0.131 | 888.755 / 888.756 / 0.007 |
| Rig Creator upper arm | 360 | 0.000 | 1.000 / 1.000 / 1.000 | 815.018 / 815.016 / 815.016 |
| Rig Creator upper arm | 400 | 0.174 | 1.000 / 1.000 / 0.174 | 797.428 / 797.429 / 0.005 |
| Rig Creator upper arm | 420 | 0.259 | 1.000 / 0.259 / 0.259 | 646.933 / 0.005 / 0.005 |
| Rig Creator body control `Root_hip` | 180 | 0.707 | 1.000 / 0.707 / 0.707 | 626.049 / 0.010 / 0.009 |
| Rig Creator body control `Root_hip` | 270 | 0.383 | 1.000 / 0.383 / 0.383 | 2526.477 / 0.012 / 0.012 |
| Rig Creator body control `Root_hip` | 300 | 0.259 | 1.000 / 0.259 / 0.259 | 2275.304 / 0.008 / 0.007 |
| Rig Creator body control `Root_hip` | 330 | 0.131 | 1.000 / 1.000 / 0.131 | 2335.901 / 1522.279 / 0.011 |
| Rig Creator body control `Root_hip` | 360 | 0.000 | 1.000 / 1.000 / 0.000 | 0.004 / 0.008 / 0.008 |
| Rig Creator body control `Root_hip` | 400 | 0.174 | 1.000 / 1.000 / 0.174 | 2307.242 / 1346.252 / 0.005 |
| Rig Creator body control `Root_hip` | 420 | 0.259 | 1.000 / 0.259 / 0.259 | 2264.173 / 0.004 / 0.005 |


Files: `results\{v3,v4_1,v5}_rig_quatkeys\` (Rigify), `results\rc_{v3,v4_1,v5}_q\` and `results\rcbody_{v3,v4_1,v5}_q\` (Rig Creator light biped, map `spine1`, arm control and body control), `results\{v4_1,v5}_rig_quatkeys_body\` (Rigify body control). Rig Creator was run headless on the maintainer's split file; its add-on was never loaded.

What does not work: a curve that turns exactly 360 degrees between two keys has length 0 in the middle. No key can keep that length. The tool writes length 1 there, and the curve changes (815 mm on the Rig Creator arm control with the keys 0 and 360). The body control passes that case because its rotation is never written. This is the same limit the Rig Creator review named.

### 3.3 (c) A press below the threshold writes and keys nothing; keys only for real changes

Changes: `DragSession.release` calls `Rig.settle` after the fit. `settle` puts back every written channel whose change since press is below `KEY_TOL_MM` (0.005 mm, location) and `KEY_TOL_DEG` (0.002 deg, rotation, measured from the vector part of the difference quaternion: the `acos` of w that I used first loses everything below 0.03 deg in single precision), and puts back everything when the dragged joint's target travel is below `TOUCH_MM` (0.005 mm). The controls it keeps are the ones the key step keys (`pending_key_filter`).

| drag size (hand, hips, foot; rest and posed start; 6 drags each) | v3: controls changed / keys added, median | 4.1 | v5 |
|---|---|---|---|
| touch_0mm | 20 (max 22) / 227 (max 227) | 0 (max 0) / 0 (max 0) | 0 (max 0) / 0 (max 0) |
| 0.001mm | 23 (max 23) / 227 (max 227) | 0 (max 1) / 0 (max 10) | 0 (max 0) / 0 (max 0) |
| 0.1mm | 23 (max 23) / 227 (max 227) | 7 (max 17) / 70 (max 168) | 7 (max 10) / 70 (max 98) |
| 1mm | 23 (max 23) / 227 (max 227) | 7 (max 18) / 70 (max 178) | 7 (max 14) / 70 (max 138) |
| normal(>50mm) | 23 (max 23) / 227 (max 227) | 16 (max 19) / 164 (max 188) | 8 (max 17) / 84 (max 168) |


Files: `results\{v3,v4_1,v5}_rig_smalldrag\smalldrag_smalldrag.json` (Rigify), `results\mx_{v4_1,v5}_smalldrag\` (Mixamo), `results\rcA_v5_smalldrag\` (Rig Creator). "Controls changed" is the number of controls whose channels differ from before the drag, measured before the key step; "keys added" is measured after the key step.

- A press that moves 0.001 mm: v3 changed and keyed every control, 4.1 keyed 10 keys on one start (the sub-threshold pole of the Mixamo review is the same kind of failure), v5 writes nothing on all six drags. Mixamo and Rig Creator: 0 controls and 0 keys for 0 and 0.001 mm.
- A real drag of 0.1 mm still changes 7 controls (median; 4.1: 7; maximum 10 against 17). The tolerance fixes the sub-threshold press and trims the maximum, but a 0.1 mm drag of the hand still moves the spine controls by more than 0.002 degrees. This part of (c) is only partly met.
- A normal drag (about 107 mm): median 8.5 controls against 16.5 in 4.1.
- Cost: restoring a sub-tolerance change moves the rig by at most the tolerance times the lever. In the 686 pinned-test rows the pinned feet moved at most 0.031 mm more than in 4.1 (`results\SUMMARY_STAGE1.json`, `pinned_rigify`); no row was worse than 0.05 mm in the target miss or the pinned move.

### 3.4 (d) Dragging a control that has no animation yet

What the kit did (v3, 4.1): the key step gave a written control with no curve one key at the drag frame. A curve with one key holds that value on every frame, so the limb stayed in the dragged pose on all frames while other parts were animated (the CloudRig review measured 75 to 98 mm; this is also what Blender's own auto key does).

What v5 does (`Rig.key_controls`, `NEW_CURVES = "bracket"`; `PUPPET_NEW_CURVES=single` gives the old behaviour): when the action already has curves and the control has none, the press value is keyed first at the key frame before and the key frame after the drag frame (nearest existing keys of any curve), then the new key. The new pose lives between those keys; outside them nothing changes. With no animation at all nothing is added (a single key, as Blender does).

| interpolation | v3 / 4.1 / v5: keys added | frames at or beyond the neighbouring keys changed (mm) | frames between (mm) |
|---|---|---|---|
| BEZIER | 197 / 158 / 414 | 61.7 / 61.7 / 0.0 | 107.9 / 107.9 / 107.9 |
| LINEAR | 197 / 158 / 414 | 61.7 / 61.7 / 0.0 | 107.9 / 107.9 / 107.9 |


Files: `results\{v3,v4_1,v5}_rig_newcurve\`. Test `newcurve`: keys on three body controls at frames 1, 11, 21, a hand drag of 0.06 H at frame 11. Cost: the key step adds the bracket keys (2 more keys per curve: 414 keys against 158). The `dragkeys` test shows the same effect: the largest change outside the neighbouring keys fell from 130 mm (4.1) to 104 mm; the rows that remain are quaternion and axis-angle keys past 180 degrees with Bezier interpolation, where Blender's auto handles of the neighbouring keys move when the key at the drag frame changes (linear rows are 0; the CloudRig review found the same).

### 3.5 (e) The kit's own tests

- `pick_control` (`rig_tests.py`): a control of whatever rotation mode the rig has; when the rig has no Euler control (or no quaternion control) the first written control with a free axis is switched in memory (`restore_rotmodes` puts it back). The frozen 4.1 `rig_tests.py touchkeys` crashed with `StopIteration` on all four other rigs (`results\oldtest_{rc,mx,arp,cloud}_touchkeys`, exit 1, `logs\oldtest_*.log`); the V5 test runs on all five:

| rig | the frozen 4.1 test script itself | touchkeys with the V5 test script: worst mesh change over frames 1..37, v3 / 4.1 / v5 |
|---|---|---|
| rigify | ran | 1380.2 (20 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) |
| rigcreator | crashed (exit 1) | 2227.1 (18 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) |
| mixamo | crashed (exit 1) | 2227.1 (18 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) |
| arp | crashed (exit 1) | 2227.1 (18 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) |
| cloudrig | crashed (exit 1) | 1749.2 (19 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) / 0.0 (0 of 36 rows over 1 mm) |


  The "worst mesh" of v3 is the old spin (keys past 180 degrees are now really tested). 4.1 and v5 are 0.0 on every rig: a touch changes nothing at any frame.
- Quaternion test keys past 180 degrees are built from the four numbers (`quat_turn`) and checked (`key_check` in `touchkeys`, see 3.2).
- `check_map.py`: (1) tests the map in every state of every switch it names (`switch_states`: the stored state, all FK, all IK, each switch at each of its two values; per state the overridden controls and the FK/IK fit as found); (2) warns when a mapped control is overridden in the rig's stored state (`warnings`, `overridden_in_stored_state`); (3) for a single-control row where one control turns several joints it writes a note (`control_also_turns`) and no problem; (4) `setprop` now tags the object so that switch drivers re-run (the CloudRig review's trap).

| check run | problems listed | controls overridden in the stored state | switch states with an overridden control | shared-control notes instead of a problem |
|---|---|---|---|---|
| CloudRig map T, 4.1 check | 5 | none | not tested | 0 |
| CloudRig map T, stage 1 check (before the state-sweep dedupe) | 13 | FK-Chest; FK-Spine | spine switch=ik | 0 |
| CloudRig map T, final code check | 6 | FK-Chest; FK-Spine | spine switch=ik | 0 |
| CloudRig map LIKOR, 4.1 check | 4 | none | not tested | 0 |
| CloudRig map LIKOR, stage 1 check | 10 | FK-Spine | all_ik, spine switch=ik | 1 |
| CloudRig map LIKOR, final code check | 3 | FK-Spine | all_ik, spine switch=ik | 1 |


The stage 1 `check` repeated the same FK-fit problem in every switch state (13 problems on map T, a defect of the stage 1 code that I found while writing this report); the final code lists a state only when its fit is clearly worse than the FK fit already reported (6 problems on map T: the 5 of 4.1 plus one new, the spine in its IK state, where the fit is 118.2 mm off at `head_end` because map T cannot write the IK spine; the three spine rows on map T are still reported as problems, as in 4.1, because the single-control test did not find other joints the control turns there; on LIKOR one such row became a note). The stage 1 results above are from the stage 1 code; the final-code checks are `results
inalT_check`, `finalLIKOR_check`, `finalrigify_check`.

### 3.6 (f) A root bone that is both the rotating joint and the translate control

Change: map field `translate.rotates` (`Rig.plan` writes one item of kind `ik_target`, which sets rotation and location together; a second entry in `fk` for the same control is skipped in the final code; `step` and `fit` skip the anchor residual for it). Test: `scripts\f_root.py` on the plain biped A (auto map, root bone turned 30 degrees and moved 20 mm, then a touch and a 150 mm hand drag):

| variant | start | drag (mm) | rig joints moved (mm) | hand miss (mm) | root rotation changed (deg) |
|---|---|---|---|---|---|
| v3_A | rest | 0 | 0.0 | 0.00 | 0.00 |
| v3_A | rest | 150 | 147.2 | 3.91 | 0.00 |
| v3_A | root_turn30_move | 0 | 67.3 | 67.34 | 30.00 |
| v3_A | root_turn30_move | 150 | 163.5 | 69.46 | 30.00 |
| v4_1_A | rest | 0 | 0.0 | 0.00 | 0.00 |
| v4_1_A | rest | 150 | 150.0 | 0.01 | 2.42 |
| v4_1_A | root_turn30_move | 0 | 0.0 | 0.00 | 0.00 |
| v4_1_A | root_turn30_move | 150 | 150.0 | 0.0085 | 2.29 |
| v4_1_B | rest | 0 | 0.0 | 0.00 | 0.00 |
| v4_1_B | rest | 150 | 150.0 | 0.01 | 2.42 |
| v4_1_B | root_turn30_move | 0 | 0.0 | 0.00 | 0.00 |
| v4_1_B | root_turn30_move | 150 | 150.0 | 0.0085 | 2.29 |
| v5_C | rest | 0 | 0.0 | 0.00 | 0.00 |
| v5_C | rest | 150 | 150.0 | 0.01 | 2.42 |
| v5_C | root_turn30_move | 0 | 0.0 | 0.00 | 0.00 |
| v5_C | root_turn30_move | 150 | 150.0 | 0.0085 | 2.29 |


Files: `results\f_root\{v3_A,v4_1_A,v4_1_B,v5_C}.json` (A = root in `fk` and as `translate`; B = the plain-chain workaround class; C = `rotates`). What this shows, as it is: the v3 two-entry form throws the root rotation away (hand miss 67.3 mm on the touch). The 4.1 two-entry form already works (the same numbers as the workaround class and as `rotates`) because v4 made the translate item keep the rotation. So on 4.1 the format limit was already gone for this subject; v5 makes it explicit (one item, no reliance on the order of two items, and `check` and the tests count the control as an FK control). The workaround class `PlainRig` is not needed. One more workaround stays in the plain-chain test, a size formula that needs a standing character: the final code adds an optional `size.scale_m` (stage 2 code; the f_root test of the stage 1 code still uses a small subclass for it).

### 3.7 (g) Documented, not fixed

Written into `MAP_GUIDE.md` item 15 and `TEST_INSTRUCTIONS.md`. Numbers from the reviews, not re-measured here, except where a result file is named: reads clamped by the puppet's limits and copied joint limits (Rigify knee keyed 200 degrees: hips drag misses 372.7 mm; the same maximum pinned move, 372.7 mm, is in the pinned-test rows of v3, 4.1 and v5, `results\SUMMARY_STAGE1.json`, `pinned_rigify.worst_pinned_move`); an IK target beyond reach (CloudRig: the worst pinned move in the regress rows is 88.2 mm in v3, 4.1 and v5); an in-between IK/FK switch value (CloudRig `mid05` rows: 6.9 deg hidden turn in v5); flips (Mixamo review: 74.8 mm hand miss, 124.5 mm pinned foot); the body turned within 8 degrees of 180 (Rig Creator review: hand misses up to 186 mm). None changed.

### 3.8 The whole-kit regression on Rigify: did anything else move?

`results\KIT_COMPARE_v4_1_v5.json` compares every result number of the kit tests (touch with 343 starts, pinned with 686 rows, keep, memory, touchkeys, dragkeys, repeat, fit, hold, roundtrip) between 4.1 and v5 stage 1 on the same rig, map and test script, timings ignored:

| test | numbers compared | numbers that differ | largest differences |
|---|---|---|---|
| touch | 5949 | 10 | rows[1]/worst_mesh_mm 0.0011 to 0.0; /worst_mesh_mm 0.0011 to 0.0 |
| pinned | 4142 | 362 | rows[22]/pinned_joints_moved_mm_max 0.0005 to 0.0313; rows[496]/pinned_joints_moved_mm_max 0.0005 to 0.0312 |
| keep | 44 | 2 | keys made with the rig's own controls (FK)/frame5_pinned_limb_joints_mm 3.7845 to 3.7817; keys made with the rig's own controls (FK)/frame11_pinned_limb_joints_mm 0.2242 to 0.2242 |
| memory | 27 | 0 |  |
| touchkeys | 328 | 0 |  |
| dragkeys | 122 | 25 | rows[12]/mesh_outside_neighbour_keys_mm 129.8077 to 0.0; rows[20]/mesh_outside_neighbour_keys_mm 129.7055 to 0.0 |
| repeat | 110 | 0 |  |
| fit | 1993 | 0 |  |
| hold | 320 | 0 |  |
| roundtrip | 375 | 0 |  |
| quatkeys | 192 | 33 | rows[9]/tool_vs_hand_key_mm 878.5151 to 0.0012; rows[15]/tool_vs_hand_key_mm 786.5098 to 0.0013 |
| smalldrag | 120 | 25 | rows[29]/keys_added 169.0 to 70.0; rows[2]/keys_added 168.0 to 88.0 |
| newcurve | 8 | 4 | rows[0]/keys_added 158.0 to 414.0; rows[1]/keys_added 158.0 to 414.0 |


How to read it: `touch` differs in 10 numbers, all the 0.001 mm that 4.1 left on a rest start and v5 puts back (now 0.0). `pinned` differs in 362 numbers; the largest increase of a pinned move is 0.031 mm (the settle step, section 3.3). `keep` differs in 2 numbers (3.7845 and 3.7817 mm at one pinned limb joint). `dragkeys` differs where the new-curve fix changed the result (section 3.4). `memory`, `touchkeys`, `repeat`, `fit`, `hold`, `roundtrip`: 0 numbers differ. The new tests (`quatkeys`, `smalldrag`, `newcurve`) differ on purpose. Against v3 (`results\KIT_COMPARE_v3_v5.json`) most numbers differ, as in the 4.1 report (the v3 write-back defects).

# 4. Stage 2 in detail: the solver `puppet`

## 4.1 What was built

- `solver\solve_puppet.py` (final code; `solve_gen.py` stays the v3 file and the default). It is `solve_gen.py` plus: per solve call `pin_rot` (world orientation held, no position pin needed), `frozen` (LOCK rotation, and the joints a LOCK stop cuts off), `frozen_root` (LOCK stop reaching the body position); pins at a point along a bone (point = joint + t (child - joint), Jacobian (1 - t) J_joint + t J_child); soft world position springs (`pos_spring`); `PuppetStaged` and `derive_stages`. With no extra argument it gives the numbers of `solve_gen.py`: `press_e+` against the default `press_e`, max joint difference 4.4e-15 m on three scenarios (`logs\equiv_press_e_plus_rigify.log`).
- `puppet.py`: `Rig.make_solver("puppet", spring=1.0)`, `Rig.make_solver("press_e+")`, `Rig.joint_masses` (vertex area by skin weight, half to the joint and half to its children; the sum is 1), `DragSession` API (`pin_specs`, `locks`, `set_pin`, `clear_pin`, `set_lock`, `clear_lock`, `toggle_authored`), map fields `pins.authored`, `locks`, `solver.stages`, `size.scale_m`; `PUPPET_PRESET=puppet` for the tests. Example map: `code\maps\rigify__biped_light__authored_example.json`.
- Preset `puppet`: every mouse move is solved in stages. Stage 1: limbs and head free, trunk frozen (clavicles and neck, spine, hips, body position). Only if the drag or a pin is still missed by more than 0.0011 H (drag) or 0.00054 H (pins), the next stage frees the clavicles and neck, then the spine, then the hips and the body position. Free parts are held in place in the room by a world position spring of weight `spring` x mass fraction (spring 1 = one thirtieth of the drag weight 30, summed over the body); the dragged limb carries no spring. Default `spring = 1`.
- Four switches per joint, usable together and on several joints: PIN location (the point stays where it is at press; any joint, or `along` a bone), PIN rotation (the joint keeps its world orientation; works alone), LOCK stop (the solve does not reach past the joint seen from the dragged joint; if the drag is below the lock, everything outside it and the body position are frozen), LOCK rotation (this joint does not bend). A pin on a joint listed in the map's `pins.orient` holds the position only; the orientation comes from a `rot` or `both` pin, or from a part pin (as before).
- Pins and locks in the map and in the session: authored entries, off by default, switched with `toggle_authored(id, on)` at press or in the middle of a drag. Test (`scripts\s2_run.py api`, files `results\s2_{rigify,plain}\t1\s2_*_api.json`): all authored entries off = no entries (0.0 mm); entries switched on in the map = the same pins and locks given explicitly (0.0 / 0.0 mm); toggled at press (0.0 / 0.0 mm); toggled in the middle of a drag: works (0.00 / 0.56 mm from the run without, the neck lock freezes `head`).

## 4.2 How it was measured

`scripts\s2_run.py` (inside Bforartists, headless): the scenarios S1 to S8, N1 to N10 and the lock cases E1 to E5 (plus E2b, E4b) of the pins review with its targets (ported from its `rv_scen.py` and `rv_locks.py`, written against short joint names so one definition runs on both rigs). Each drag: start from the rest pose (S8: from the pose the last drag left), 40 smooth mouse moves; every move is solved (`DragSession.move`), written to the controls and evaluated (`write_step`); release = the kit's fit. All numbers are measured on the rig (`joint_world`), not on the puppet. Plain biped: `A.blend` of the plain-chain test, map built from the bones alone (`scripts\plain5.py`, every deform bone a ball joint, no limits, root written with `translate.rotates`). Rigify: the Rigify light biped with its v3 map (limits, hold, spine share), FK mode. "Old solver" = `press_e+` (same numbers as the default `press_e`). The pictures are drawn from the evaluated rig mesh (`caps_*.npz`) by `scripts\draw5.py`.

The old solver's plain-biped numbers match the pins review's "limits off" numbers (S1: head 704 mm, as in the review), so the harness reproduces the earlier measurements.

## 4.3 Scenario results

Rigify light biped (old / puppet). Result file `results\s2_rigify\main\s2_rigify_{S,N}.json`, summary `results\SUMMARY_STAGE2_main.json`:

| scenario | target miss, worst (mm) | pin moved, worst (mm) | free parts moved, worst (mm) | free parts, median (mm) | head moved, worst (mm) | limit used, max (0..1) | joints at a limit (count) | step median (ms) | step worst (ms) |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 181.4 / 184.5 | 0.94 / 0.94 | 897 / 294 | 882 / 234 | 750 / 254 | 1.00 / 1.00 | 8 / 5 | 11 / 52 | 20 / 88 |
| S2 | 250.5 / 249.6 | 1.97 / 2.06 | 92 / 25 | 75 / 24 | 2 / 2 | 1.00 / 1.00 | 2 / 4 | 15 / 60 | 22 / 80 |
| S3 | 0.8 / 0.8 | 0.03 / 0.00 | 93 / 0 | 70 / 0 | 81 / 0 | 1.00 / 0.68 | 2 / 0 | 16 / 19 | 20 / 23 |
| S4 | 21.0 / 5.4 | 0.39 / 0.10 | 768 / 227 | 476 / 64 | 768 / 126 | 1.00 / 1.00 | 6 / 5 | 19 / 36 | 21 / 87 |
| S5 | 95.9 / 95.9 | 1.02 / 1.01 | 205 / 203 | 136 / 97 | 159 / 115 | 1.00 / 1.00 | 5 / 7 | 10 / 37 | 25 / 88 |
| S6 | 16.5 / 4.6 | 0.00 / 0.00 | 919 / 286 | 699 / 197 | 827 / 129 | 1.00 / 1.00 | 4 / 3 | 15 / 44 | 21 / 79 |
| S7 | 0.7 / 0.7 | 0.0095 / 0.00 | 10 / 0 | 10 / 0 | 3 / 0 | 0.56 / 0.56 | 0 / 0 | 9 / 7 | 18 / 13 |
| S8 | 230.9 / 121.2 | 31.39 / 0.10 | 992 / 108 | 165 / 26 | 479 / 49 | 1.00 / 1.00 | 3 / 6 | 13 / 24 | 21 / 85 |
| N1 | 0.2 / 2.5 | 0.0006 / 0.0035 | 758 / 277 | 758 / 277 | 560 / 248 | 0.67 / 1.00 | 0 / 1 | 14 / 46 | 16 / 87 |
| N2 | 0.041 / 0.6 | 0.0086 / 0.00 | 401 / 0 | 401 / 0 | 302 / 0 | 0.38 / 0.37 | 0 / 0 | 7 / 22 | 10 / 25 |
| N3 | 0.4 / 0.6 | 0.0029 / 0.00 | 332 / 0 | 332 / 0 | 332 / 0 | 0.57 / 0.46 | 0 / 0 | 21 / 15 | 23 / 24 |
| N4 | 35.2 / 35.2 | 0.35 / 0.35 | 99 / 98 | 99 / 98 | 192 / 192 | 0.26 / 0.29 | 0 / 0 | 12 / 38 | 18 / 64 |
| N5 | 0.7 / 0.8 | 0.00 / 0.00 | 7 / 0 | 7 / 0 | 7 / 0 | 0.59 / 0.60 | 0 / 0 | 7 / 7 | 19 / 12 |
| N6 | 13.7 / 3.3 | 0.0032 / 0.0079 | 131 / 142 | 131 / 142 | 131 / 99 | 0.28 / 0.53 | 0 / 0 | 7 / 24 | 13 / 27 |
| N7 | 9.5 / 10.0 | 0.02 / 0.02 | 249 / 147 | 249 / 147 | 96 / 51 | 0.87 / 0.48 | 0 / 0 | 9 / 41 | 13 / 69 |
| N8 | 17.1 / 17.2 | 0.17 / 0.17 | 146 / 145 | 146 / 145 | 0.17 / 0.17 | 0.59 / 1.00 | 0 / 2 | 10 / 30 | 17 / 52 |
| N9 | 8.7 / 2.9 | 0.0045 / 0.0040 | 1003 / 307 | 1003 / 307 | 767 / 307 | 1.00 / 1.00 | 3 / 3 | 21 / 23 | 23 / 92 |
| N10 | 0.000 / 7.8 | 0.00 / 0.00 | 300 / 294 | 300 / 294 | 300 / 292 | 0.00 / 0.99 | 0 / 2 | 5 / 37 | 7 / 53 |


Plain biped (old / puppet). `results\s2_plain\main\s2_plain_{S,N}.json`:

| scenario | target miss, worst (mm) | pin moved, worst (mm) | free parts moved, worst (mm) | free parts, median (mm) | head moved, worst (mm) | limit used, max (0..1) | joints at a limit (count) | step median (ms) | step worst (ms) |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 40.8 / 41.7 | 0.41 / 0.40 | 704 / 374 | 470 / 244 | 704 / 284 | 0.00 / 0.00 | 0 / 0 | 9 / 42 | 16 / 73 |
| S2 | 234.0 / 234.0 | 3.13 / 3.13 | 212 / 40 | 177 / 35 | 3 / 3 | 0.00 / 0.00 | 0 / 0 | 15 / 61 | 18 / 79 |
| S3 | 0.7 / 0.7 | 0.02 / 0.00 | 146 / 0 | 61 / 0 | 62 / 0 | 0.00 / 0.00 | 0 / 0 | 14 / 18 | 16 / 20 |
| S4 | 1.7 / 1.5 | 0.02 / 0.02 | 1011 / 70 | 546 / 0 | 1011 / 16 | 0.00 / 0.00 | 0 / 0 | 14 / 18 | 15 / 75 |
| S5 | 95.9 / 95.9 | 1.04 / 1.04 | 205 / 202 | 105 / 98 | 126 / 115 | 0.00 / 0.00 | 0 / 0 | 11 / 42 | 25 / 77 |
| S6 | 1.0 / 3.2 | 0.00 / 0.00 | 621 / 278 | 433 / 196 | 549 / 101 | 0.00 / 0.00 | 0 / 0 | 7 / 39 | 11 / 69 |
| S7 | 0.6 / 0.7 | 0.0017 / 0.00 | 409 / 0 | 369 / 0 | 409 / 0 | 0.00 / 0.00 | 0 / 0 | 13 / 5 | 18 / 11 |
| S8 | 1.4 / 1.6 | 0.03 / 0.02 | 1070 / 114 | 177 / 0 | 604 / 43 | 0.00 / 0.00 | 0 / 0 | 11 / 17 | 16 / 72 |
| N1 | 0.1 / 1.9 | 0.0015 / 0.00 | 664 / 252 | 664 / 252 | 576 / 168 | 0.00 / 0.00 | 0 / 0 | 11 / 37 | 14 / 61 |
| N2 | 0.027 / 0.3 | 0.0043 / 0.00 | 371 / 0 | 371 / 0 | 316 / 0 | 0.00 / 0.00 | 0 / 0 | 5 / 19 | 8 / 22 |
| N3 | 0.3 / 0.6 | 0.0012 / 0.00 | 395 / 0 | 395 / 0 | 395 / 0 | 0.00 / 0.00 | 0 / 0 | 18 / 12 | 19 / 21 |
| N4 | 30.1 / 30.1 | 0.30 / 0.30 | 98 / 95 | 98 / 95 | 194 / 194 | 0.00 / 0.00 | 0 / 0 | 11 / 44 | 15 / 73 |
| N5 | 0.6 / 0.8 | 0.00 / 0.00 | 677 / 0 | 677 / 0 | 641 / 0 | 0.00 / 0.00 | 0 / 0 | 14 / 5 | 15 / 9 |
| N6 | 2.3 / 1.8 | 0.0020 / 0.0034 | 161 / 143 | 161 / 143 | 143 / 96 | 0.00 / 0.00 | 0 / 0 | 17 / 41 | 18 / 49 |
| N7 | 9.5 / 10.0 | 0.02 / 0.03 | 234 / 147 | 234 / 147 | 80 / 45 | 0.00 / 0.00 | 0 / 0 | 7 / 39 | 11 / 61 |
| N8 | 15.1 / 15.2 | 0.15 / 0.15 | 147 / 146 | 147 / 146 | 0.15 / 0.15 | 0.00 / 0.00 | 0 / 0 | 9 / 29 | 15 / 55 |
| N9 | 0.2 / 2.0 | 0.0018 / 0.0030 | 1083 / 281 | 1083 / 281 | 973 / 253 | 0.00 / 0.00 | 0 / 0 | 17 / 20 | 18 / 76 |
| N10 | 0.000 / 7.9 | 0.00 / 0.00 | 300 / 294 | 300 / 294 | 300 / 292 | 0.00 / 0.00 | 0 / 0 | 3 / 41 | 6 / 54 |


"Target miss" = distance of the dragged point from the target on the rig, worst over the targets of the scenario (S5, S2 and S1 T2 contain targets no solver can reach with the pins fixed). "Limit used" = the largest share of a joint limit (hinge range or box) in the end pose; "joints at a limit" = joints at 98 % or more of a limit, summed over the targets. The plain biped has no limits. Time per step = one mouse move: solve, write to the controls, one dependency update.

| solver | drags | step median of medians (ms) | step worst (ms) | solver alone, median of medians (ms) | solver alone, worst (ms) |
|---|---|---|---|---|---|
| old | 46 | 13.4 | 24.8 | 10.2 | 21.3 |
| puppet | 46 | 28.3 | 92.0 | 25.1 | 88.6 |


| solver | drags | step median of medians (ms) | step worst (ms) | solver alone, median of medians (ms) | solver alone, worst (ms) |
|---|---|---|---|---|---|
| old | 46 | 13.7 | 24.6 | 12.2 | 21.3 |
| puppet | 46 | 19.5 | 78.7 | 18.5 | 77.1 |


## 4.4 Lock cases

Largest difference of the end pose (any joint, any drag of the case, mm, measured on the rig) of each kind against "no pin or lock" and against PIN rotation, `results\s2_{rigify,plain}\joints\s2_*_E.json`, summary `results\SUMMARY_E.json`. Rigify:

| case | solver | PIN_loc: vs none / vs PIN rot (mm) | PIN_rot: vs none / vs PIN rot (mm) | PIN_both: vs none / vs PIN rot (mm) | LOCK_rot: vs none / vs PIN rot (mm) | LOCK_stop: vs none / vs PIN rot (mm) | LOCK_both: vs none / vs PIN rot (mm) |
|---|---|---|---|---|---|---|---|
| E1 | old | 645 / 660 | 54 / 0 | 679 / 694 | 0 / 54 | 0 / 54 | 0 / 54 |
| E1 | puppet | 419 / 365 | 56 / 0 | 380 / 326 | 0 / 56 | 0 / 56 | 0 / 56 |
| E2 | old | 219 / 219 | 0.06 / 0 | 219 / 219 | 0 / 0.06 | 0 / 0.06 | 0 / 0.06 |
| E2 | puppet | 216 / 216 | 51 / 0 | 216 / 216 | 51 / 24 | 8 / 43 | 102 / 50 |
| E2b | old | 432 / 477 | 337 / 0 | 433 / 476 | 0 / 337 | 0 / 337 | 0 / 337 |
| E2b | puppet | 139 / 138 | 23 / 0 | 107 / 105 | 36 / 13 | 9 / 14 | 75 / 52 |
| E3 | old | 695 / 642 | 510 / 0 | 502 / 591 | 493 / 537 | 502 / 591 | 502 / 591 |
| E3 | puppet | 147 / 337 | 225 / 0 | 369 / 346 | 26 / 215 | 150 / 337 | 370 / 347 |
| E4 | old | 218 / 218 | 0 / 0 | 218 / 218 | 0 / 0 | 0 / 0 | 0 / 0 |
| E4 | puppet | 213 / 204 | 40 / 0 | 213 / 204 | 37 / 35 | 1 / 39 | 39 / 37 |
| E4b | old | 214 / 214 | 0 / 0 | 161 / 161 | 0 / 0 | 0 / 0 | 0 / 0 |
| E4b | puppet | 165 / 196 | 31 / 0 | 118 / 132 | 1 / 30 | 0 / 31 | 1 / 30 |
| E5 | old | 225 / 294 | 116 / 0 | 105 / 74 | 115 / 68 | 105 / 74 | 105 / 74 |
| E5 | puppet | 74 / 81 | 19 / 0 | 83 / 81 | 17 / 21 | 75 / 81 | 83 / 81 |


Plain biped:

| case | solver | PIN_loc: vs none / vs PIN rot (mm) | PIN_rot: vs none / vs PIN rot (mm) | PIN_both: vs none / vs PIN rot (mm) | LOCK_rot: vs none / vs PIN rot (mm) | LOCK_stop: vs none / vs PIN rot (mm) | LOCK_both: vs none / vs PIN rot (mm) |
|---|---|---|---|---|---|---|---|
| E1 | old | 199 / 199 | 0 / 0 | 199 / 199 | 0 / 0 | 0 / 0 | 0 / 0 |
| E1 | puppet | 200 / 200 | 0 / 0 | 199 / 199 | 0 / 0 | 0 / 0 | 0 / 0 |
| E2 | old | 219 / 219 | 0.00 / 0 | 219 / 219 | 0 / 0.00 | 0 / 0.00 | 0 / 0.00 |
| E2 | puppet | 216 / 216 | 60 / 0 | 216 / 216 | 60 / 20 | 12 / 48 | 126 / 66 |
| E2b | old | 529 / 518 | 194 / 0 | 528 / 516 | 0 / 194 | 0 / 194 | 0 / 194 |
| E2b | puppet | 154 / 184 | 30 / 0 | 111 / 111 | 41 / 11 | 11 / 19 | 85 / 55 |
| E3 | old | 342 / 556 | 348 / 0 | 302 / 434 | 41 / 337 | 304 / 435 | 304 / 435 |
| E3 | puppet | 136 / 181 | 75 / 0 | 235 / 181 | 25 / 75 | 140 / 181 | 236 / 181 |
| E4 | old | 219 / 219 | 0.00 / 0 | 219 / 219 | 0 / 0.00 | 0 / 0.00 | 0 / 0.00 |
| E4 | puppet | 214 / 205 | 47 / 0 | 214 / 205 | 43 / 27 | 2 / 45 | 46 / 29 |
| E4b | old | 245 / 245 | 0.00 / 0 | 161 / 161 | 0 / 0.00 | 0 / 0.00 | 0 / 0.00 |
| E4b | puppet | 192 / 232 | 40 / 0 | 118 / 133 | 2 / 38 | 0.02 / 40 | 2 / 38 |
| E5 | old | 169 / 250 | 82 / 0 | 79 / 96 | 113 / 82 | 73 / 96 | 79 / 96 |
| E5 | puppet | 69 / 74 | 54 / 0 | 76 / 74 | 41 / 13 | 69 / 74 | 76 / 74 |


Pin along a bone (E4b drag, left foot pinned fully), Rigify and plain:

| solver | miss, toe joint pinned (mm) | miss, point on the ankle bone t=1 (mm) | miss, point t=0.5 (mm) | hips moved: toe pin / t=1 / t=0.5 (mm) |
|---|---|---|---|---|
| old | 14.6 | 14.6 | 84.1 | 136 / 136 / 66 |
| puppet | 14.7 | 14.6 | 82.0 | 135 / 136 / 69 |


| solver | miss, toe joint pinned (mm) | miss, point on the ankle bone t=1 (mm) | miss, point t=0.5 (mm) | hips moved: toe pin / t=1 / t=0.5 (mm) |
|---|---|---|---|---|
| old | 1.1 | 1.1 | 1.3 | 149 / 149 / 149 |
| puppet | 4.8 | 4.6 | 5.0 | 145 / 145 / 145 |


Reading: in the old solver LOCK rotation, LOCK stop and both change a part with no task by 0 mm (E2, E4), as the pins review found: the old solver carries a free part rigidly, so a lock has nothing to cut. In `puppet` the same locks change the pose (E2: up to 102 (Rigify) and 126 (plain) mm), because free parts lag. A pin on the ball of the foot at t=1 equals the toe-joint pin. The pin at t=0.5 (middle of the foot bone) differs: it is a different point.

## 4.5 Known side effects, measured

| rig | case | solver | hips (mm) | chest (mm) | head (mm) | right hand tip (mm) | left foot (mm) | right foot (mm) | body position (mm) | target miss (mm) |
|---|---|---|---|---|---|---|---|---|---|---|
| rigify | N10 hips down 300 | old | 300 | - | 300 | 300 | 300 | 300 | - | 0.000 |
| rigify | N10 hips down 300 | puppet | 292 | - | 292 | 69 | 294 | 294 | - | 7.8 |
| rigify | S6 T1 | old | 44 | 125 | 479 | - | 43 | 43 | 44 | 4.4 |
| rigify | S6 T1 | puppet | 70 | 87 | 41 | - | 26 | 26 | 70 | 1.8 |
| rigify | S6 T2 | old | 165 | 283 | 827 | - | 165 | 165 | 165 | 16.5 |
| rigify | S6 T2 | puppet | 211 | 244 | 129 | - | 72 | 72 | 211 | 4.6 |
| rigify | N5 kick | old | 7 | 7 | 7 | - | 424 | 7 | - | 0.7 |
| rigify | N5 kick | puppet | 0 | 0 | 0 | - | 424 | 0 | - | 0.8 |
| plain | N10 hips down 300 | old | 300 | - | 300 | 300 | 300 | 300 | - | 0.000 |
| plain | N10 hips down 300 | puppet | 292 | - | 292 | 66 | 294 | 294 | - | 7.9 |
| plain | S6 T1 | old | 2 | 115 | 196 | - | 222 | 220 | 2 | 0.2 |
| plain | S6 T1 | puppet | 0 | 97 | 43 | - | 0 | 0 | 0 | 1.6 |
| plain | S6 T2 | old | 10 | 297 | 549 | - | 578 | 577 | 10 | 1.0 |
| plain | S6 T2 | puppet | 100 | 253 | 101 | - | 68 | 26 | 100 | 3.2 |
| plain | N5 kick | old | 6 | 266 | 641 | - | 424 | 616 | - | 0.6 |
| plain | N5 kick | puppet | 0 | 0 | 0 | - | 424 | 0 | - | 0.8 |


- **Floating arms (N10, nothing pinned, hips pulled down 300 mm).** Old: everything moves 300 mm together (the right hand tip too). `puppet`: the hips move 292 mm and the right hand tip only 69 mm on Rigify (66 mm on the plain biped): the free arm keeps its place in the room, so relative to the body it rises. The target is missed by 7.8 mm (Rigify) because the body is held back by the springs.
- **Lean, not a leg swing (S6, N5).** With nothing pinned, old: the doll pivots on its hips (S6 T2 Rigify: feet 165 mm, head 827 mm). `puppet`: the chest leans (244 mm), the feet move 72 mm and the head 129 mm. A kick (N5) moves nothing but the kicking leg (7 mm of free parts before, 0 after on Rigify).
- **Time.** See the timing tables above. The solver alone is 25 ms median, 89 ms worst against 10 and 21 ms for the old one (Rigify). Up to four solves per move (one per stage) explain it.
- **Spring strength** (one number, default 1; 0.3, 1 and 3 run on S1, S3, S5, S6, N10; `results\s2_*\sp03` and `sp3`):

| scenario | rig | spring 0.3 | spring 1 (default) | spring 3 |
|---|---|---|---|---|
| S1 | rigify | miss 181.8, over 10 mm: 2, free 509, head 509 | miss 184.5, over 10 mm: 2, free 294, head 254 | miss 187.1, over 10 mm: 2, free 187, head 112 |
| S1 | plain | miss 41.0, over 10 mm: 1, free 407, head 406 | miss 41.7, over 10 mm: 1, free 374, head 284 | miss 44.7, over 10 mm: 1, free 350, head 241 |
| S3 | rigify | miss 0.8, over 10 mm: 0, free 0, head 0 | miss 0.8, over 10 mm: 0, free 0, head 0 | miss 0.8, over 10 mm: 0, free 0, head 0 |
| S3 | plain | miss 0.7, over 10 mm: 0, free 0, head 0 | miss 0.7, over 10 mm: 0, free 0, head 0 | miss 0.7, over 10 mm: 0, free 0, head 0 |
| S5 | rigify | miss 95.9, over 10 mm: 3, free 204, head 117 | miss 95.9, over 10 mm: 3, free 203, head 115 | miss 96.0, over 10 mm: 4, free 197, head 110 |
| S5 | plain | miss 95.9, over 10 mm: 3, free 204, head 118 | miss 95.9, over 10 mm: 3, free 202, head 115 | miss 95.9, over 10 mm: 4, free 196, head 110 |
| S6 | rigify | miss 1.5, over 10 mm: 0, free 284, head 211 | miss 4.6, over 10 mm: 0, free 286, head 129 | miss 13.2, over 10 mm: 1, free 279, head 104 |
| S6 | plain | miss 1.9, over 10 mm: 0, free 296, head 216 | miss 3.2, over 10 mm: 0, free 278, head 101 | miss 8.8, over 10 mm: 0, free 278, head 101 |
| N10 | rigify | miss 2.5, over 10 mm: 0, free 299, head 297 | miss 7.8, over 10 mm: 0, free 294, head 292 | miss 20.3, over 10 mm: 1, free 292, head 280 |
| N10 | plain | miss 2.5, over 10 mm: 0, free 299, head 297 | miss 7.9, over 10 mm: 0, free 294, head 292 | miss 20.2, over 10 mm: 1, free 291, head 280 |


  Stronger springs mean a calmer body and a larger miss when nothing is pinned (S6 and N10). The value 1 sits in the middle; it was fixed by the pins review before these runs, not tuned here.

## 4.6 The stage 1 safety tests again, with `puppet` on Rigify

`PUPPET_PRESET=puppet` on the final code, compared with the default solver on the final code (`results\KIT_COMPARE_final_puppet.json`; files `results\puppet_rig_*` and `results\final_rig_*`):

| test | numbers compared | numbers that differ | largest differences |
|---|---|---|---|
| touch | 5949 | 0 |  |
| pinned | 4142 | 2760 | rows[209]/dragged_joint_miss_mm 1.4027 to 88.8605; rows[209]/skeleton_miss_mm 1.4028 to 88.8605 |
| keep | 44 | 30 | keys made with the rig's own controls (IK)/controls_changed 14.0 to 2.0; keys made with the rig's own controls (FK)/controls_changed 11.0 to 3.0 |
| memory | 27 | 0 |  |
| touchkeys | 328 | 0 |  |
| dragkeys | 122 | 51 | rows[19]/step_frame_after 29.0 to 7.0; rows[8]/step_frame_after 5.0 to 27.0 |
| repeat | 110 | 0 |  |
| fit | missing |  |  |
| hold | missing |  |  |
| roundtrip | missing |  |  |
| quatkeys | 192 | 64 | rows[12]/tool_vs_before_far_frames_mm 748.2558 to 1406.2919; rows[12]/tool_vs_hand_key_mm 772.2863 to 1408.78 |
| smalldrag | 120 | 54 | rows[9]/keys_added 70.0 to 207.0; rows[19]/keys_added 158.0 to 30.0 |
| newcurve | 8 | 4 | rows[1]/keys_added 414.0 to 351.0; rows[0]/keys_added 414.0 to 351.0 |


(`fit`, `hold`, `roundtrip` show as missing: they were not run with `puppet`.)

- A press with no movement writes nothing: `touch` (343 starts x 22 grabs) 0 numbers differ and the worst mesh change is 0.000 mm. Keyed animation stays untouched: `touchkeys` (36 rows) and `repeat` (5 rows, 50 touches each): 0 numbers differ, 0.0 mm. 
- `dragkeys`, `smalldrag`, `newcurve`, `keep` differ because `puppet` writes other controls for the same drag (different solution, not damage): `newcurve` frames at or beyond the neighbouring keys changed 0.0 mm; `smalldrag`: a touch and a 0.001 mm press change 0 controls (max 0 controls changed over 12 drags).
- `quatkeys` with `puppet`: the same single failing row as with the default solver, the exactly 360 degree key (length 0).
- `pinned` (686 rows): median target miss for hand drags 0.66 mm against 0.03 mm with the default solver, for hips drags 3.88 against 1.33 mm; rows where `puppet` misses by more than 5 mm more than the default: hand 11, hips 4 (hips: IK targets moved up, combined poses: up to 87.5 mm); where it is better by more than 5 mm: hand 6. Worst pinned-foot move: 372.7 mm default, 366.7 mm with `puppet` (the clamped read of a knee turned 200 degrees, a documented limit, in both).

# 5. Picture files

`pictures\` holds 50 sheets, 1600 px wide, each under 400 KB (135 KB the largest): `rigify_S1..S8.png`, `rigify_N1..N10.png`, `rigify_E1.png`, `E2`, `E2b`, `E3`, `E4`, `E4b`, `E5` and the same with `plain_` in front. Drawn from the evaluated rig mesh after the write-back. Viewed and corrected: the layout (front above, side below, captions under each column, one legend) was checked on `plain_S1`, `plain_E1`, `rigify_E4b` and `rigify_S5`; the first drawing had no problems that needed a fix beyond the layout of the caption block. The side view is narrow, which leaves white space; the pictures stay readable. Not every one of the 50 sheets was inspected by eye.

# 6. What is still open

- (c) A 0.1 mm drag still changes and keys 7 controls (median, max 10). A tolerance relative to the lever arm of each control would be needed; not built.
- An exact 360 degree quaternion key pair (curve length 0) still fails (815 mm on Rig Creator, 772 mm on Rigify).
- Partly overridden controls (switch between 0 and 1) are still written, with the gain applied to the change since press: CloudRig `mid05`: hidden turn 6.9 deg.
- Bezier auto handles of the neighbouring keys still change frames beyond the neighbouring keys (up to 104 mm in `dragkeys`; 0 with linear keys).
- Stage 2: the free arms float (N10); S5 (hands and feet pinned) and N4, N7, N8 hit the reach limits of every solver (miss 10 to 96 mm); a floor for location pins on the feet is not built; the cost is 2 to 4 times the time per step; per-joint spring overrides are not built; the modal operator (`drag_op.py`) was not changed to pass pins and locks.
- Documented, not fixed (item g): clamped reads and copied joint limits, an IK target beyond reach, an in-between IK/FK switch, flips, a body turned within 8 degrees of 180.

# 7. What got worse

Stage 1:
- Pinned feet move up to 0.031 mm more than in 4.1 in the pinned test (the restore of sub-tolerance changes). No row more than 0.05 mm worse in miss or pinned move.
- CloudRig map LIKOR at the in-between switch value 0.5: 4 rows worse by more than 0.5 mm, the largest 1.63 mm (hand drag). Against v3 map T: 3 rows worse by more than 0.5 mm, largest 1.05 mm.
- More keys when a control with no curve is dragged in an animated action: 414 against 158 keys (bracket keys).
- Time of `release` and of the write was not measured separately in stage 1 (not checked).

Stage 2 (`puppet` against the old solver):
- Time per step: 28 against 13 ms median, 92 against 25 ms worst (Rigify); plain biped 20 against 14 ms, worst 79 against 25 ms.
- Target miss larger where the old solver was exact: N10 7.8 mm (old 0.0), N1 Rigify 2.5 mm (old 0.2), N2 0.6 (old 0.04), S6 plain 3.2 mm (old 1.0), N1 plain 1.9 (old 0.1).
- Free arms float when the body drops (N10).
- Rigify N6: the largest free-part move is 142 mm against 131 mm (head 99 against 131 mm).
- In the stage 1 `pinned` test, hips drags from IK-target-moved and combined starts: `puppet` misses by up to 87.5 mm more (4 rows); hand drags from keyed quaternion starts up to 27 mm more (11 rows).
- The tuned-after-looking caveat of the spring value 1 (chosen by the pins review after seeing 0.3, 1, 3).

# 8. Not tested

IK mode through the rig with `puppet` (all stage 2 runs are FK mode on Rigify); any rig other than the plain biped and the Rigify light biped in stage 2; the modal operator, a real mouse, undo, auto key, NLA in a window; stage 1 on Rigify beyond the kit tests (CloudRig and Rig Creator were run with the harnesses named above; ARP and Mixamo only with `touchkeys`, and Mixamo with `smalldrag`); the flipped limbs, clamped reads, IK reach and 180 degree cases (item g); live lengths; floor and gravity; whether an animator prefers the `puppet` look (not asked); the drift and magnet tests with `puppet`; the pictures were not all inspected by eye.

# 9. Files

- `code_stage1\`, `code\` (+ `FREEZE.txt`), `TEST_INSTRUCTIONS.md`, `MAP_GUIDE.md`, this report.
- `scripts\`: `s2_run.py`, `scen5.py`, `plain5.py`, `draw5.py`, `notes5.json`, `rv_cloud.py` (copy of the CloudRig review harness), `f_root.py`, summary scripts `summ1.py`, `summ_cloud.py`, `summ_s2.py`, `summ_e.py`, `summ_extra.py`, `cmp_kits.py`, `make_tables.py`, `assemble_report.py`, `mark_v5.py`, `v5marks.py`. Run scripts: `run_t.sh`, `run_h.sh`, `run_cloud.sh`, `run_s2.sh`, `batch*.txt`.
- `results\`: stage 1 `{v3,v4_1,v5}_rig_*`, `cloudrig\`, `rc*`, `*_touchkeys`, `*_smalldrag`, `f_root\`, `*_check`; stage 2 `s2_rigify\`, `s2_plain\` (`main`, `joints`, `sp03`, `sp3`, `t1`), `puppet_rig_*`, `final_rig_*`, `finalrc_*`; summaries `SUMMARY_*.json`, `KIT_COMPARE_*.json`; `_superseded_prefinal\` = earlier stage 2 runs before the last code change (the pin-orientation fix and the final marking), kept, not used.
- `logs\`: one log per run.
