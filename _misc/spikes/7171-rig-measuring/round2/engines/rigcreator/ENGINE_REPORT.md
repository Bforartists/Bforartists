# Rig Creator 1.5.3: the frozen measurer on all 18 rigs of the row

Build `5.4.0 Alpha daac4b00d943`. Frozen files unchanged (sha256 checked before and after, all five OK). The add-on was not installed or run.

## Summary

The row holds two different kinds of rig. They are reported apart and never added together.

- **Human template** (7 files, 962 bones, 188 deform flagged, 22 joints scored): strict 12 of 22 on every file. Truth control is valid for 20 of 22 (18 of 22 against my first table). The two joints that are wrong on every route are `hips` and `spine1`. The measurer finds 0 of 4 IK ends, 0 of 4 poles and 0 of 4 IK/FK switches. 26 to 60 s per file. The score is the same on all seven bodies.
- **Generator chains** (11 files, 8 to 120 bones, 4 to 52 joints per file; per-file scores in table 1b). Every FK chain joint is right (144 of 144). Every IK-solved thigh and shin is wrong (36 of 36), and every IK end (foot) is right (18 of 18). IK ends found on 18 of 18 limbs, poles on 2 of 18 limbs, no switches exist. Under 0.5 s per file.
- **Why the human template scores 0 on IK, switches and poles.** The IK/FK switch is not a bone property. It lives in a property group the add-on registers on the armature object (`RGC_Armature_GrupsProps[0].arm_ik_fk_L` and so on). All 250 drivers that read it are invalid when the add-on is not registered. The rig then stays in the state stored in the file: FK, pole off, stretch off. The measurer only looks for switches on bones and only sees that one state. A second cause, found when I put the rig in its IK state: the deform bones of the human template are not parented to each other (the arm, forearm and hand have no deform ancestor), so the measurer cannot build an IK chain from them.
- **Truth table integrity.** My hand-written table named 101 controls per human file. Posing every pose bone against every joint bone found 82 to 95 more controls that pass the check (10 to 14 valid, the rest twist-only). The table in the hands of one careful reader is incomplete, as in the earlier experiment. Both versions are scored (see section 2).

## 1. Score table

Columns: joints scored (and joints whose truth is "no own control"), strict (measured best control equals my primary), any route (measured control is primary or valid in either route; first table / after the posing scan), truth control in the measurer's qualifying list, IK ends found, IK/FK switches found, poles found, body control, evaluations, measurer seconds. All rigs unchanged (hash equal), no `Dependency cycle` line in any log, the rig chosen is the generated `RC RIG ...` every time. Two repeat runs (`biped_light`, `quad_dog`) gave bit-identical response arrays (max difference 0.0).

### 1a. Human template (22 joints per file)

| file | joints (null) | strict | any route v1 / v2 | in qualifying list | IK ends | switches | poles | body (truth Root_move) | evals | s |
|---|---|---|---|---|---|---|---|---|---|---|
| biped_light | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | Root_hip | 8006 | 26.0 |
| biped_heavy | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | Root_hip | 7701 | 60.0 |
| biped_tail | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | Root_hip | 7995 | 42.4 |
| body_male_realistic | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | Root_hip | 7276 | 42.3 |
| body_female_realistic | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | Root_hip | 7248 | 35.7 |
| body_female_stylized | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | Root_hip | 7491 | 44.6 |
| body_male_stylized | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | Root_hip | 7268 | 34.7 |

- Hand corrections (22 minus any route): 4 with the first table, 2 with the scanned table. The 2 are `hips` and `spine1` on every file.
- The body control is scored wrong because my primary is `Root_move`; `Root_hip` is in my `also` list and passes the translation check (moves 188 of 188 deform bones). Lenient reading: right.
- The timing for `biped_heavy` (60 s) was taken while my pose checks ran in parallel; `biped_light` (26 s, run alone) is the clean number. Total for the 7 files: 286 s. The 962-bone run cost 8000 evaluations at 3.3 ms each; all 962 bones are candidates (the old model assumed 0.34, so it underestimates the count of candidates by 3 times; the time still came in under the 41 to 122 s estimate).
- False IK ends: `cont_spine.007` on every file (an eyelid bone moves "like an end"), plus up to 9 face and head controls on the four body files.

### 1b. Generator chains (joint list = every deform bone, no twist splits)

| file | joints (null) | strict | any route | in qualifying list | IK ends | poles | switches | body | evals | s |
|---|---|---|---|---|---|---|---|---|---|---|
| leg_single | 4 (2) | 2 | 2 | 4 | 1/1 | 0/1 | none exist | measured `cont_ik_thigh.L.003`, truth none: wrong | 89 | 0.0 |
| leg_pair | 9 (4) | 5 | 5 | 9 | 2/2 | 0/2 | none | FKhips.001 right | 189 | 0.1 |
| leg_digitigrade | 4 (2) | 2 | 2 | 4 | 1/1 | 0/1 | none | wrong (as leg_single) | 90 | 0.0 |
| quad_dog | 30 (8) | 22 | 22 | 30 | 4/4 | 0/4 | none | FKspine.01.001 right | 505 | 0.2 |
| quad_horse | 30 (8) | 22 | 22 | 30 | 4/4 | 0/4 | none | right | 507 | 0.2 |
| wing_bird | 28 (4) | 24 | 24 | 28 | 2/2 | 0/2 | none | right | 409 | 0.1 |
| wing_dragon | 52 (8) | 44 | 44 | 52 | 4/4 | 2/4 | none | right | 771 | 0.4 |
| hand_realistic | 21 (0) | 21 | 21 | 21 | no IK | none | none | measured `FKforearm.L.001`, truth none: wrong | 247 | 0.2 |
| foot_realistic | 12 (0) | 12 | 12 | 12 | no IK | none | none | wrong (`FKshin.L.001`) | 166 | 0.2 |
| head_stylized | 4 (0) | 4 | 4 | 4 | no IK | none | none | wrong (`FKchest.001`) | 55 | 0.0 |
| head_animation_realistic | 4 (0) | 4 | 4 | 4 | no IK | none | none | wrong (`FKchest.001`) | 55 | 0.1 |

- v1 and v2 of the chain tables give the same strict and any-route numbers (the scan only adds twist-only helper controls, which the strict rule does not count).
- "Strict" here counts a joint with truth "none" as right only if the measurer names no control. For these rigs "any route" equals strict.
- Hand corrections (joints minus any route): 2, 4, 2, 8, 8, 4, 8, 0, 0, 0, 0.
- Extra IK end candidates (false positives): on `quad_dog`, `quad_horse`, `wing_dragon` the front legs also report `cont_ik_front_thigh.L/R.001` and `ik_front_thigh.L/R.001` (the IK root controls).
- Mirror pairs found (not scored): 71 on the human file, 15 on the dog, 26 on the dragon.

## 2. Truth tables

All tables are in `truth\`. `rigcreator__<id>.json` is v1, `rigcreator__<id>__v2.json` is v2.

- **How v1 was written.** From the rig dump (bones, parents, constraints, locks, collections, custom shapes), the 250 drivers of the human file, and the control names at the end of `texts\RIG_NOTES.txt`. Chain tables: every deform bone copies one control with Copy Transforms (`FK<name>.00N`, or the IK helper `ik_<first>.00N`), so the table was derived from that rule (`code\make_truth_rc_chain.py`). Human table: `code\make_truth_rc_human.py`, one table for all seven bodies.
- **Checked by posing** (`code\verify_rc.py`, a copy of `verify_truth.py` that can also set the add-on's switches by evaluating its drivers, see section 4). Result: 0 disagreements after correction on all 18 files. The draft first run overturned 6 of 101 posed claims on `biped_light` (4 `partial` entries pointed at a neighbouring segment, 2 `reject` entries passed on the twist axis) and 2 of 17 on `leg_single` (the helper `ik_thigh.L.002` passes on the twist axis). No `primary` claim was overturned (25 primaries per human file). Weak point: I had run probe scans before writing the human table, so the 0 of 25 is not an independent figure.
- **Template carry-over.** The human table was generated by script for all 7 bodies and verified by posing on each (101 claims per file, 0 disagreements). Control names are identical on all seven.
- **v2 = v1 plus an exhaustive scan** (`verify_rc.py allpass`, `code\amend_truth.py`): every pose bone is rotated about each free axis and tested against every joint bone with the same pass rule. A control that passes on two axes or all free axes is added to `valid`; one that passes on one axis (nearly always the twist axis) to `partial`. Whole-body roots (`Root_*`) go to `body_like` and are not valid. Added per file: human 82 to 95 (10 to 14 valid), dog and horse 12 partial, dragon 12, bird 8, leg_pair 4, leg_single and leg_digitigrade 2, hand, foot, heads 0. The scan is independent of the measurer. For the humans it was done before I opened any score. For `leg_single`, `leg_pair`, `leg_digitigrade` and `quad_dog` I had printed the v1 scores before the amendment; the additions there were all `partial` and changed no number.
- **Not independent of the measurer's data:** I peeked at the measurer's list of tracked deform bones on `biped_light` (to learn that unweighted `def_hand_L` is tracked as a pass-through bone) before the table was final. I did not look at any `fk` answer before.
- **Convention for rigs without an IK/FK switch** (all chains): the control that turns the joint goes in the `fk` slot, and IK-solved joints repeat it in `ik`. Strict score reads `fk.primary`.
- **Choices a reviewer should challenge:**
  - `hips` (def_spine.001): primary `rot_spine_DOWN.002`. The control named `hips` turns the bone by 1.5 (rejected by the 0.8 to 1.25 rule). `Root_hip` passes but is a whole-body root.
  - `spine1` (def_spine.002): null. Every control that turns it by 1.0 also turns `def_spine.001`; `cont_spine.002` only rolls it.
  - `clav` (def_shoulder_L.001, segment whose head is at the spine): null by the head rule. `shoulder_L` turns `def_shoulder_L.002` (head in the middle of the clavicle), not `.001`. If the clavicle joint is read as `.002`, the truth control is `shoulder_L` and the measurer returns exactly that (checked in the result file), which would make strict 14 of 22.
  - The upstream test (rule c) is empty for most human template bones, because their deform bones have no deform parent (section 4). Pivot (rule b) is what rejects parent controls here.

## 3. Misses and causes

### 3a. Human template (same 10 strict misses on every file; 2 remain misses on any route)

| joint | truth | measurer | cause class |
|---|---|---|---|
| hips | `rot_spine_DOWN.002` | `Root_hip` (moves all 96 tracked bones, pivot 0) | truth table question: a whole-body root passes the 1:1 test on the pelvis. I rejected it because a lower-reaching control passes. Truth control is in the qualifying list (rank 7). Also: the engine's own `hips` control has gain 1.5 and fails. |
| spine1 | none | `Root_move` (pivot 15 mm) on `biped_light`; `Root_hip` on male_realistic and male_stylized | fault of the measurer's rules: a control that carries 96 of 96 bones is accepted as the FK control because its pivot is within tolerance. Same defect as on the Rigify biped. Both root controls give a miss. |
| clav_L, clav_R | none | `rot_spine_UP.002` | truth table question (joint bone choice). `rot_spine_UP.002` is valid for `def_shoulder_L.001` (passes on XYZ), so it is a pass on any route. Truth was null by the head rule. |
| uarm_L/R, thigh_L/R | `fk_arm_*.001`, `fk_leg_*.001` | `root_arm_*`, `root_leg_*` | valid but another valid control chosen. `root_arm_L` turns the bone 1:1 on all three axes. The engine's `fk_arm_L.001` turns it 1:1 on X and Z but 0.5 on Y because the twist is split over two segments. The measurer ranks the all-axes control first. |
| toe_L/R | `fk_leg_*.004` | `rot_feet_*` | valid but another valid control chosen (both turn the toe 1:1 on all axes). |

Truth control missing from the qualifying list: spine1, clav_L, clav_R only (truth null, the measurer returns a control).

**IK ends 0/4, poles 0/4, switches 0/4 (mechanisms):**
- Switch: a property on the armature object, read by drivers through a group only the add-on registers. With the group absent every driver is invalid (250 of 250 on `biped_light`). Scripts being off is not the cause: the drivers are simple expressions and evaluate with scripts off once the group exists. Measured by a stand-in group of my own (not the add-on) registered before the file loads: 229 drivers valid, and Blender's own evaluation matches my emulator for IK/FK, stretch and pole toggles. The measurer reads custom properties of bones only, so it lists 0 switch candidates.
- State: the stored constraint values are the FK state with pole off and stretch off (add-on property defaults are IK, pole on, stretch on). The measurer scored that one state, so IK ends and poles were not exercised.
- When I wrote the property defaults (IK state) into the rig in memory and ran the unchanged measurer (tag `mIK`, `biped_light` only): poles 4 of 4 found, IK ends still 0 of 4, switches 0 of 4, strict 4 of 22, any route 12 of 22 (the FK controls no longer move the joints). IK ends stay 0 of 4 because the arm, forearm, hand, shin and clavicle bones have no deform ancestor (the controls they hang from have no parent), so the measurer's chain walk is empty.
- False IK end `cont_spine.007` (an eyelid bone) in both states.

### 3b. Generator chains

- All 36 misses are IK root or middle joints (`thigh`, `shin`, `front_thigh`, `front_shin`) where truth is "none". The measurer names a helper that rotates the bone on its twist axis only: `cont_ik_<first>.002` for the thigh, `ik_<first>.002` for the shin. My posing scan confirms both pass 1:1 on Y and fail on X and Z, so they are `partial` in v2. Cause: fault of the measurer's rules (a one-axis pass of a helper bone without a custom shape is taken as the joint's control). The truth control (none) is in the qualifying list because the list holds those helpers.
- Poles 0 of 18 limbs in the chains except 2 on the dragon front legs. The pole works (my check: 0.05 m moves the chain by 0.05 rad with the end fixed). The measurer's nudge is 1 % of body height; the bend it produces is 0.0087 rad on the dog, below the 0.02 rad limit in the pole rule. On the dragon front legs it is 0.024 rad (found). The dragon hind legs would be 0.026 rad but are not found: unknown.
- Body control wrong on the five parts without a torso (leg_single, leg_digitigrade, hand, foot, two heads: the measurer always names one). Right on the other 6 files (first control of the root chain, which also moves only 18 to 20 of 30 bones on the dog because the IK feet are world-space; there is no control that moves all of them).
- Everything else (FK chains of spines, necks, tails, wings, fingers, toes, 144 joints) is right and has the truth control in the qualifying list.

### 3c. Comparison with the earlier experiment

Earlier: 17 to 19 of 22 on untuned rigs. Here: 18 of 22 (v1) or 20 of 22 (v2) valid on the human template, 12 of 22 strict. The failures repeat: whole-body root ranked for a joint with no own control, parent/limb-root control ranked over the engine's FK control, IK ends and switches missed. New failure: deform bones with no deform parent.

## 4. Engine facts (for the rig description)

### Human template (bone names for `biped_light`; same on all seven)

- **IK/FK switch.** Four floats on the armature object (not on a bone): `rig["RGC_Armature_GrupsProps"][0]["arm_ik_fk_L"]`, `arm_ik_fk_R`, `leg_ik_fk_L`, `leg_ik_fk_R`. 0 = FK, 1 = IK, default 1.0. Each drives, through an identity F-curve, the influence of `Copy Transforms.001` (the IK copy) on `rot_arm_L.001..003` and `rot_leg_L.001..004`; the FK copy (`fk_arm_L.00N`, `fk_leg_L.00N`) stays at 1.0 underneath. Works only when the add-on has registered the group before the file loads; with the group missing all drivers are invalid and the file stays in the stored state (FK). Fingers have their own: `<finger>_fk_a_ik_L/R` (default 0.0) and a master `fingers_fk_a_ik_L/R`; tongue `tongue_ik_fk`.
- **Quirk.** For arms the left bones read the right-side properties (`arm_rot_R`, `arm_stretch_to_R`, `elbow_cartoon_R`) and the reverse.
- **Stretch.** Both IK constraints have `use_stretch` driven by `arm_stretch_to_*`, `leg_stretch_to_*` (default 1 = on; set 0 to turn off). IK stretch factor 0.1. Stored in the file: off. Deform segments also use Stretch To (volume XZX, swing Y) to the next `cont_*` helper, so each limb segment scales along its length when a helper moves.
- **Pole.** Controls `polearm_L/R`, `poleleg_L/R` (shape circle, locked rotation), parented to `ROOT_POLEARM_L` / `ROOT_POLELEG_L` with `subpolearm_L` / `subpoleleg_L` as the line. Each IK helper bone carries two IK constraints, one with the pole and one without. The one with the pole has its influence driven by `arm_rot_*` / `leg_rot_*` (default 1 = pole on; stored in the file 0). The one without pole stays at 1.0. Posing check with the IK state: translating the pole bends the chain and keeps the end fixed on all four limbs.
- **IK controls.** End `ik_arm_L.003` (hand), `ik_leg_L` (foot); parent bone `ik_arm_L.003.001` / `ik_leg_L.005` has an Armature constraint (follow targets). Chain root `ik_arm_L.001`, `ik_leg_L.001` (shape, rotation locked except Y). Foot roll `rot_ik_leg_L`. Thigh, shin, upper arm, forearm have no own control in IK (verified by posing).
- **Follow/parent.** `arm_followed_L/R` (0 to 4): weights of the Armature constraint on `ik_arm_L.003.001`, targets `Root_move, Root_hip, rot_spine_UP.002, shoulder_L, root_arm_L`. `leg_followed_L/R` (0 to 2): targets `Root_move, Root_hip, root_leg_L` on `ik_leg_L.005`. Finger `<finger>_followed_L/R` (0 to 5); pole `arm_pole_followed_*`, `leg_pole_followed_*`. File default weight is on `Root_move`.
- **Spine.** Deform: `def_spine.001` (pelvis), `.002` to `.004` (spine), `.005` (neck), `.006` (head); `def_hip_L/R` are pelvis helpers. Controls (collection `Torso`, `Head`): `hips` and `shoulders` are the headline controls with gain 1.5 (hips: pelvis 1.5; shoulders: `def_spine.004` 1.5, `.003` 0.5), because `rot_spine_DOWN.001/.002` and `rot_spine_UP.001/.002` copy their rotation at 0.5 and 1.0 and are chained. The 1:1 controls are `rot_spine_DOWN.002` (pelvis), `rot_spine_UP.001` (spine2, X and Z), `rot_spine_UP.002` (spine3), `neck`, `head`. `def_spine.002` has no own control. `cont_spine.001..008` (collection `Torso_Def`) only roll the segment (the aim is a Stretch To to the next one); they are position handles. Shared controls: `rot_spine_UP.002` also turns `def_shoulder_L.001`.
- **Root and body.** Chain `Root_move.002` > `Root_move.001` > `root_rotation` > `Root_move` (Copy Location from `root_rotation`) > `Root_hip` > `hips`, `shoulders` (collection `Roots`, `SubRoots`). `Root_move` and `Root_hip` each translate all 188 deform bones. `root_rotation` rotates about the hips.
- **Limb controls.** FK `fk_arm_L.001..003`, `fk_leg_L.001..004` (collections `Arm_FK_L`, `Leg_FK_L`); `fk_arm_L.001` turns the upper arm by 0.5 on its twist axis (twist is split over two deform segments, `def_arm_UP_L.001/.002`). Limb root `root_arm_L`, `root_leg_L` (turns the whole limb). Clavicle `shoulder_L` (turns `def_shoulder_L.002`). Toe: `fk_leg_L.004`, `rot_feet_L`.
- **Deform skeleton.** 188 deform bones, 67 with direct weights, 29 more tracked as pass-through (96 total). Deform bones are parented to non-deform `cont_*` bones that have no parent, so there is no deform chain for arms, forearm, hand, shin, clavicle. The real hierarchy is made by Copy Transforms plus Stretch To constraints.
- **Fingers.** Per finger `root_<finger>_L`, `rot_<finger>_L`, `fk_<finger>_L.00N`, `ik_<finger>_L.00N`, switches above. Not scored (30 joints per human not in the list).
- **Face.** Controls `cont_*` in collections `Face`, `EyeBrow`, `Eye`, `Mouth`, `Teeth`, `Tongue`, deform bones in hidden `*_Def` collections; properties `eyes`, `head`, `corner_mouth_L/R`, `arc_L/R`. Base bones `base_*` (collection `Base_Face`) were not fitted. Not scored.
- **Defaults of the stored file.** FK, pole off, stretch off. Defaults of the property group: IK, pole on, stretch on.

### Generator chains

- Deform bones copy a control with Copy Transforms. FK chain controls: `FK<bone>.00N` (circle shape), each parented to the previous one; the first control's parent is the bone the chain hangs from (`FKneck.01.001` hangs from the deform `spine.05`; `FKspine.01.001` and `FKchest.001` have no parent). No locks.
- IK limbs, per first bone `<b>` (`thigh.L`, `front_thigh.L`): `cont_ik_<b>.001` (root, cube), `ik_<b>.001` (cube, rotation locked except Y), `ik_<b>.002`, `.003` (helpers, no shape), `cont_ik_<b>.003` (end target, no parent: world space), `cont_ik_<b>.004` (pole, sphere), `cont_ik_<b>.002` (helper, no shape). Thigh and shin have no own control. Toe: `FKtoe.L.001`.
- IK constraint on `ik_<b>.002`: chain 2, pole `cont_ik_<b>.004`, `use_stretch` True (stretch on, IK stretch 0.1), pole always on. No switch, no property, no driver (0 drivers on the dog and leg files). Stretch cannot be turned off except by editing the constraint.
- No IK/FK switch, no follow/parent switch, no master root (the body moves with the first FK control; the IK feet do not follow). Poles are not parented to the body: they hang from `cont_ik_<b>.002`, which is parented to the spine root.
- `leg_pair`: `FKhips.001`, `FKtoe.*` and the right-side IK controls have no custom shape.

## 5. Across subjects

- **Human template:** the score does not depend on the body. All seven files give strict 12, any route 18 (v1) or 20 (v2), 19 in the qualifying list, the same misses. The measured control differs on 2 of 22 joints on only two bodies (`spine1`: `Root_hip` instead of `Root_move` on male_realistic and male_stylized), both wrong anyway. Pivot of the wrong control at `spine1` changes with body: 15.0 mm (biped_light, heavy, tail) against 1.1 to 4.4 mm on the bodies. Rest offset of the largest file (female_realistic, 6.7 mm) changes nothing. Same template, same answer: the score depends on the template.
- **Chain template:** depends on what the joint is, not on the subject. FK chains: 144 of 144 right on 8 subject types (spine, neck, tail, wings, fingers, toes, forearm, shin, heads). IK thigh and shin: 36 of 36 wrong. IK foot: 18 of 18 right. Subjects with more legs just repeat the same pattern.
- Between templates: the human template (add-on generated, 962 bones) scores lower on strict because of spine controls with gains and shared roots; the plain chains are easier because each joint has exactly one visible control.

## 6. Proposals (not applied to any score)

- Switches: read object-level custom properties and property groups, not only bone properties. This rig needs it for 8 limb switches and the finger, pole and follow switches.
- Take the deform hierarchy from constraints (Copy Transforms, Stretch To) when deform bones are not parented to each other, or the IK chain walk finds nothing.
- Do not accept as joint control a candidate that passes on one axis only when two others fail; and do not accept a control that moves every tracked bone (96 of 96) as the FK control of a joint.
- Pole rule: scale the nudge so the expected bend is above the 0.02 rad limit, or measure the bend relative to the nudge.
- Report no body control for parts that have no torso.

## 7. Not checked

- The real add-on and its UI. The switch behaviour with the group registered was checked with my own stand-in group on `biped_light` only; the emulator in `verify_rc.py` was compared with Blender's own evaluation on that one file (IK/FK, stretch and pole). The other six humans are assumed to behave the same.
- The IK route scored by the measurer: only `biped_light` in IK state (diagnostic, section 3a). The IK/FK pair of states for the other humans was not run through the measurer.
- Fingers (30 joints per human), face (jaw, eyes) and `def_hip` helpers: not scored. Mirror pairs: found but not scored.
- A second person re-posing with other step sizes (0.1 and 0.4 rad) or other switch states: not done. Only 0.2 rad, pole at the stored property values.
- Rule (c) of the posing check is empty for most human template bones (no deform parents), so "nothing upstream" was not tested there; only pivot and gain were.
- Why the dragon hind-leg poles are not found (angle 0.026 rad is above the limit): unknown.
- Whether weights (automatic) change anything: not tested.
- Rig Creator rigs where the notes that come with the file say the generator warns about IK/FK snapping: not checked.
- `biped_heavy`: the measurer counted weights from all 5 meshes (121 tracked deform bones against 96 on `biped_light`). The extra bones did not change any scored joint.

## 8. Files

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)

All under `engines/rigcreator/`:
- `ENGINE_REPORT.md` (this file)
- `truth\rigcreator__<id>.json` (v1, verified) and `truth\rigcreator__<id>__v2.json` (scan added); `truth\draft\` (first drafts, posing results `verify_*.json`, `allpass_*.json`)
- `results\mF_<id>.json`, `_resp.npz` (18 files), `mIK_` (diagnostic), `t2_` (repeat runs), `scoreM_*.json`, `summary_mF_*.txt`, `table_rows.json`
- `logs\` (run logs, posing logs `verify_*.txt`, `set1.txt`, `set2.txt`, `allpass.txt`)
- `dumps\` (rig dumps, drivers, weights, properties)
- `code\` frozen copy (`frozen\`), `run_one.sh`, `run_set.sh`, `run_master.py`, `run_master_state.py` and `rc_emul.py` (diagnostic: driver values written before the unchanged measurer), `verify_rc.py` (+ `vrc.sh`), `make_truth_rc_human.py`, `make_truth_rc_chain.py`, `amend_truth.py`, `score_master.py`, `report_table.py`, `standin_check.py`, `standin_check2.py`, dump scripts.
