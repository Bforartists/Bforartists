# Engine report: `mixamo` (Mixamo add-on 1.2.3 control rig on locally built skeletons)

Frozen measurer (hashes re-checked after the runs: unchanged), build `5.4.0 Alpha daac4b00d943`, scripts off, five files run:
`biped_light`, `biped_heavy`, `biped_tail`, `body_male_realistic`, `body_female_stylized`. Folder: `engines/mixamo/`.
There is no `leg_single` and no non-human file for this engine. The add-on was not installed or run. Fingers (heavy and body files) were not scored.

## Summary

- **Strict score is 17 of 22 on all five files.** Any route 18 of 22, truth control in the qualifying list 22 of 22. The same four joints miss on every file: both clavicles and both feet. Hand corrections a user would make: 4 per file (22 minus any route).
- The score depends on the template, not the body. Five files, two body kinds, five different meshes and weights: identical joint scores and identical misses.
- The control rig changes the measurer's job completely against a plain Mixamo skeleton (section 4). The measurer still reaches 22 of 22 joints in its qualifying list.
- IK/FK switch: found 4 of 4 on every file, all change constraint influences, and it works with scripts off (the drivers are simple expressions).
- Two things differ by body: IK arm ends (2 of 4 on the three T-pose bipeds, 4 of 4 on the two real bodies) and two truth entries (foot in the IK route, section 5).
- Body control is wrong on all five (measurer: `Ctrl_Hips`; my table: `Ctrl_Master`). This is a truth-table question with two valid answers (section 3).

## Table

Joint list `human22` (22 joints, no joint without a bone of its own, none shares a bone; truth `null` entries only in the IK route). Computing time is the measurer's collect time, one Blender start-up (about 2 s) extra.

| File | Joints scored | Strict | Qualifying (truth control in list) | Any route / valid | IK ends | Poles | IK/FK switches | Body | Evals | Time | Rig unchanged |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `mixamo__biped_light` (98 bones, 25 deform) | 22 | 17 | 22 | 18 | 2/4 | 4/4 | 4/4 | wrong (table) | 2624 | 1.5 s | yes |
| `mixamo__biped_heavy` (168, 65) | 22 | 17 | 22 | 18 | 2/4 | 4/4 | 4/4 | wrong (table) | 3936 | 4.4 s | yes |
| `mixamo__biped_tail` (98, 25) | 22 | 17 | 22 | 18 | 2/4 | 4/4 | 4/4 | wrong (table) | 2616 | 2.4 s | yes |
| `mixamo__body_male_realistic` (168, 65) | 22 | 17 | 22 | 18 | 4/4 | 4/4 | 4/4 | wrong (table) | 3912 | 4.2 s | yes |
| `mixamo__body_female_stylized` (168, 65) | 22 | 17 | 22 | 18 | 4/4 | 4/4 | 4/4 | wrong (table) | 3886 | 3.7 s | yes |

Other numbers (all files): no dependency-cycle lines in any log; limb mirror pairs 0 of 8 (the measurer finds 17 pairs on `biped_light`, none of the 8 limb joint pairs); false IK ends 12 per file (foot-roll and heel helpers, `Foot_IK_target_*`, `ToeEnd_*`); false poles 3 to 6 per file (`Ctrl_Hand_IK_*`, `ForeArm_IK_*`, `Foot_IK_target_*`). Repeat run of `biped_light`: response arrays bit-identical (max difference 0.0). Measurer reports "deform 24" tracked for the 25 flagged bones on the 98-bone files (one flagged bone has no weights; not identified).
Earlier experiment on a comparable item: 17 to 19 of 22 on untuned rigs. 17 of 22 is inside that range; the failure causes below repeat two of its causes (helpers ranked first, parent-carrying controls).

## 1. Truth tables (written before opening any result)

Written by reading `dump_rig.py` output (bones, parents, constraints, collections, custom properties) and `dump_drivers.py` output (all 100 drivers, the four properties), then posed with `verify_truth.py`, then swept with `code/sweep_valid.py` (every CTRL bone against every deform bone, FK and IK state; independent of the measurer). The file has no text blocks; the notes that come with the file name only `Ctrl_Hand_IK_Left`, `Ctrl_Foot_IK_Left`, `Ctrl_Head`, `Ctrl_<Finger>N_Left`.

| File | Draft primary claims | Overturned by posing | Added by the sweep |
|---|---|---|---|
| `biped_light` | 28 | 0 | 2 pairs of `partial` entries (hips: `Ctrl_Master` turns it about Y only; thigh in IK: `Ctrl_Foot_IK_*` about Z, `Ctrl_Foot_01_*` about X) |
| `biped_heavy`, `biped_tail` | 28 each | 0 | same |
| `body_male_realistic`, `body_female_stylized` | 28 each | 2 primary (`Ctrl_Foot_IK_L/R` as IK control of the foot) and 2 partial (`Ctrl_Foot_01_L/R` for the thigh) | |

So the draft held on the bipeds (0 of 28 overturned, against 5 of 31 on the Rigify biped) and failed in 4 entries per real body. Cause on the real bodies: rotating `Ctrl_Foot_IK_*` turns the foot 1:1 but also bends the thigh and shin (upstream ratio 0.256 against a limit of 0.1), so there is no own IK control for the foot there. The table is not carried from one subject to the next without checking: it needed a change on 2 of 5 files. Final tables: 26 or 28 primary claims, 1 valid, 3 or 5 partial, 15 or 17 reject entries (negative tests, all fail as expected, including every FK control in the IK state, which proves the switch works).

Table content (same on all files, template names with `Left`/`Right`): hips `Ctrl_Hips_Free` (valid `Ctrl_Hips`); `Ctrl_Spine`, `Ctrl_Spine1`, `Ctrl_Spine2` for spine1 to spine3; `Ctrl_Neck`; `Ctrl_Head`; `Ctrl_Shoulder_<S>`; FK `Ctrl_Arm_FK`, `Ctrl_ForeArm_FK`, `Ctrl_Hand_FK`, `Ctrl_UpLeg_FK`, `Ctrl_Leg_FK`, `Ctrl_Foot_FK`, `Ctrl_Toe_FK`; IK `Ctrl_Hand_IK`, `Ctrl_Foot_IK` (bipeds only), `Ctrl_Toe_IK`; IK ends `Ctrl_Hand_IK_<S>`, `Ctrl_Foot_IK_<S>`; poles `Ctrl_ArmPole_IK_<S>`, `Ctrl_LegPole_IK_<S>`; switch `ik_fk_switch`.

## 2. Misses and causes (identical on all five files)

| Joint (both sides) | Truth | Measured | Cause |
|---|---|---|---|
| clavicle (`Shoulder`) | `Ctrl_Shoulder_<S>` | `Ctrl_Spine2` (pivot 101 to 116 mm from the shoulder head, truth control is 6th in the qualifying list) | **Fault of the measurer's rules.** `Ctrl_Shoulder` turns only the shoulder bone: the FK arm hangs from `Ctrl_Spine2`, not from the shoulder control, so the shoulder control carries no deform child. The measurer prefers a control that "carries children", and `Ctrl_Spine2` passes its pivot test (111 mm, 6 % of height) although it also turns the deform ancestor `Spine2`. The posing definition (rule c, no ancestor turned) rejects `Ctrl_Spine2`. |
| foot | `Ctrl_Foot_FK_<S>` | `Foot_FK_<S>` | **Fault of the measurer's rules (helper ranked first).** `Foot_FK_<S>` is a hidden MCH bone, child of `Ctrl_Foot_FK_<S>`, which the deform foot actually copies. It gives the identical response (ratio 1.0, pivot 0, same 3 bones). `Ctrl_Foot_FK` is rank 2 in the qualifying list and has a custom shape and a visible collection; the ranking uses neither. |

Other deviations that do not change the strict score:
- Hips: measured `Ctrl_Hips` (valid, passes XYZ and carries the spine chain), table primary is `Ctrl_Hips_Free`. Counted right under any route, wrong under strict (that is where 17 against 18 comes from).
- Arm IK ends 0 of 2 on `biped_light`, `biped_heavy`, `biped_tail`. **Rule of the measurer that does not hold for a nearly straight limb.** From the response data: nudging `Ctrl_Hand_IK_Left` in X turns the upper arm by 0.052 rad and the forearm by 0.015 rad in the same sense; Z gives the same; Y (along the arm) moves the hand by 0.001 because the IK does not stretch. The measurer requires opposite turning senses in the chain, so no axis qualifies and the control is listed as a false pole instead. The arm bend at rest is 6.3 degrees on `biped_light` and 17.3 degrees on `body_male_realistic`, where 4 of 4 ends are found. The link between bend angle and result is an inference from two files; the legs (bend 5.5 and 3.7 degrees) are found on all files, so the bend angle alone is not the whole story (the leg foot target is moved in more directions). Not tested further.
- Body control: see section 3.
- Wrong state: the FK answer for hand carries a tie with `Ctrl_Hand_IK_<S>` reported at state 1. The known defect (state with all switches flipped) appears in the data (the arm FK answers are all at "state 1"). Not scored separately.

Cause classes: rules of the measurer 2 (clavicle, foot) plus one geometry-dependent rule (arm end); property of the engine the method cannot see with scripts off: none; truth-table question: body control, hips (`Ctrl_Hips` against `Ctrl_Hips_Free`); unknown: why 24 of 25 deform bones are tracked.

## 3. Body control (truth question)

Posing (`code/sweep_valid.py`, 0.1 m translations): `Ctrl_Master` carries all deform bones in both switch states. `Ctrl_Hips` carries all in the FK state but only 13 to 17 of 25 in the IK state (IK hands and feet are children of `Ctrl_Master` through `CHILD_OF` and stay). The Rigify table chose the torso-like control (`torso`) and listed the world `root` as "also", and the measurer's ranking rule prefers the control that drags fewer rig bones. By that rule `Ctrl_Hips` is the analogue of `torso` and `Ctrl_Master` the analogue of `root`. I wrote `Ctrl_Master` before the run (the control that moves the whole body in every state) and did not change it afterwards. Scored against it the body is wrong; scored against the Rigify convention it would be right on all five files. Two valid answers.

## 4. What the control rig changes for the measurer (extra check on `biped_light`)

The earlier experiment found a plain Mixamo skeleton needs no hand correction. There each deform bone is its own control (posing `mixamorig:LeftArm` turns the arm).

On this file (measured from the response data, `results/mM_mixamo__biped_light.json`):
1. **The deform bones are no longer controls.** Every deform bone except the two toe-end bones carries a `COPY_TRANSFORMS` / `COPY_LOCATION` / `COPY_ROTATION` constraint that overwrites its pose with a control's pose. Posing the deform bones directly moves nothing for 23 of 25 (only `LeftToe_End` and `RightToe_End`, which have no constraint, respond). A measurer that used the deform bones as controls would get 0 of 22. This one searches 98 candidates and gets 22 of 22 into its qualifying list.
2. **New helper chain.** 35 MCH bones (hidden collection) and 38 CTRL bones sit between the control and the deform bone. Helpers give the same response as the control above them, so they compete. This is the source of the foot miss.
3. **Controls are shared by hierarchy, not by gain.** Spine controls form a parented chain `Ctrl_Master > Ctrl_Hips > Ctrl_Spine > Ctrl_Spine1 > Ctrl_Spine2 > Ctrl_Neck > Ctrl_Head`, each turning its own joint 1:1 about its own head and carrying everything above. No gains other than 1.
4. **IK/FK switching exists.** Plain skeleton: one state. Control rig: the default state is IK; FK controls do nothing in IK and IK controls do nothing in FK (posing check, negative tests). The measurer needs the switch states; it found all four properties and flipped them (6 states on `biped_light`, 2624 evaluations, 1.5 s).
5. **The clavicle control does not carry the arm** (the FK arm bone is parented to `Ctrl_Spine2` and only copies the location of `Ctrl_Shoulder`). This breaks the "own control carries its children" assumption and causes the clavicle miss.
6. **A body control question appears** (`Ctrl_Master` against `Ctrl_Hips`); a plain skeleton has only `Hips`.

Net effect: the score that a plain skeleton gives for free (22 of 22 by construction) becomes 17 of 22 strict, 18 of 22 any route, 22 of 22 in the qualifying list, with 4 hand corrections.

## 5. Engine facts for the rig description

- **IK/FK switch.** Custom property `ik_fk_switch` (float, 0.0 to 1.0, default 0.0, description "IK-FK switch value") on the pose bone of the IK end control: `Ctrl_Hand_IK_Left`, `Ctrl_Hand_IK_Right` (arms), `Ctrl_Foot_IK_Left`, `Ctrl_Foot_IK_Right` (legs). **0 = IK, 1 = FK.** One switch per limb, no combined switch. It is read by drivers (type SCRIPTED, expressions `var` and `1-var`, a single variable) and so works with scripts off: 100 drivers. They set (a) the influence of the constraints `FK_follow` (leg deform bones `UpLeg`, `Leg`, `Foot`), `FK_Rot_follow` and `FK_Scale_follow` (`ToeBase`), `FK_Follow` (arm deform bones), and (b) `custom_shape_scale_xyz` of the controls (FK shapes at scale `var`, IK shapes at `1-var`: the inactive set is shown with scale 0). The IK constraints themselves stay at influence 1; the deform bone copies the IK mechanism at influence 1 and the FK control at influence 0 in the IK state.
- **Switch is not a rest-pose copy.** No snapping operator is needed for the measurer; switching state shifts the response (FK controls turn 0 deform bones in IK state, 3 to 5 in FK state).
- **Stretch.** The four IK constraints have `use_stretch = False`, chain count 2, 500 iterations. No stretch property and no stretch-to constraints. Limbs do not stretch.
- **Poles.** `Ctrl_ArmPole_IK_<S>`, `Ctrl_LegPole_IK_<S>` are always active in the IK state (no on/off property; the IK constraint has `pole_subtarget` set at influence 1). Leg poles are children of the foot IK control through `CHILD_OF` (follow the foot); arm poles follow `Ctrl_Hips` through `CHILD_OF`. The measurer finds all 4 poles on all files.
- **IK ends.** Arms: `Ctrl_Hand_IK_<S>` is the IK target (and the hand rotation: `COPY_ROTATION` from it). Legs: `Ctrl_Foot_IK_<S>` is the root of a foot-roll mechanism (`FootHeelOut/In/Mid_<S>`, `ToeEnd_<S>`, `Ctrl_FootRoll_Cursor_<S>`, `Foot_IK_target_<S>`, `Ctrl_Foot_01_<S>`, `Ctrl_Toe_IK_<S>`); the IK target is the MCH bone `Foot_IK_target_<S>`, not a control, and foot roll is a location-driven cursor (`TRANSFORM` constraints). Hands and feet IK controls are parented to nothing and follow `Ctrl_Master` by `CHILD_OF`; there is no parent switch.
- **Spine.** One control per joint, 1:1, no gains: `Ctrl_Spine`, `Ctrl_Spine1`, `Ctrl_Spine2` (joints Spine, Spine1, Spine2), `Ctrl_Neck`, `Ctrl_Head` as a parented chain. Shoulders `Ctrl_Shoulder_<S>` are children of `Ctrl_Spine2`; the FK arm (`Ctrl_Arm_FK_<S>`) is parented to `Ctrl_Spine2` and copies the location of the shoulder control (so rotating the shoulder control does not carry the arm).
- **Root and body.** `Ctrl_Master` (no deform bone, top of the hierarchy, CTRL collection). `Ctrl_Hips` child of `Ctrl_Master`, carries the spine chain and `Ctrl_Hips_Free`; `Ctrl_Hips_Free` carries the hips deform bone (via `Hips_Free_Helper`) and the leg roots but not the spine chain.
- **Follow/parent switches:** none (the only custom property in the whole rig is `ik_fk_switch`). Bone collections: `DEF` (hidden), `CTRL` (visible, 38 bones), `MCH` (hidden, 35 bones).
- **Fingers:** `Ctrl_<Finger><n>_<Side>`, one control per finger joint (15 controls per hand for joints 1 to 3 of 5 fingers; the deform joint 4 of each finger has no constraint and no control), no IK/FK, no extra property. **Face:** none (rig has no face bones).
- **Rotation modes:** quaternion and XYZ euler both occur. Rest offset of the mesh 0.02 to 0.07 mm.
- **Cost:** 0.4 to 0.9 ms per evaluation (the rig has 100 simple drivers). 1.5 to 4.4 s per file.

## 6. Across the engine's subjects

- Strict, any route, qualifying score and the four misses: identical on all five. Body shape (stylized, realistic, light, heavy with clothes, tail mesh) changes nothing in the scored list.
- What changes with the body: IK arm ends (2 of 4 on the three bipeds, 4 of 4 on the two real bodies; see the arm-bend remark above, inference) and the false-pole count (6 on the bipeds, 3 to 4 on the bodies); and the truth table itself (foot in the IK route, 4 entries on the real bodies).
- `biped_tail` has the same 98 bones as `biped_light`: the Mixamo skeleton has no tail chain, so the tail mesh is not rigged by this engine and no tail joints exist to score.
- Statement limit: one add-on version, one template, a locally built skeleton, no Mixamo-made skinning. "Depends on the template, not the body" is supported on two body kinds and the three bipeds; it says nothing about another engine.

## 7. Proposals (not applied, no score changed)

- Prefer a control in a visible bone collection (or with a custom shape) over a hidden helper when the responses are identical. Evidence: both foot misses on all five files.
- For a candidate control, fail it when it turns a deform ancestor of the joint (the posing definition, rule c). Evidence: both clavicle misses, `Ctrl_Spine2` turns `Spine2`.
- Relax the "opposite senses" test of IK ends for nearly straight chains, or test end following alone. Evidence: arm ends 0 of 2 on three files.
These were not run. A proposal tested on these files would no longer count as a result for them.

## 8. Not checked

- Fingers (30 joints on the heavy and body files), toe-end and head-top bones, the face (none).
- A second person re-posing the tables with other step sizes (0.1 and 0.4 rad) and other switch states; only 0.2 rad, other switches at default, was used. The check and the table were written by the same person.
- The other three real bodies (`body_female_realistic`, `body_male_stylized`) and every non-human file (none exist for this engine).
- Whether the arm-end result follows the arm bend angle (two files compared); whether the measurer would find the arm end if the arm were bent by hand (not modified, no rig changed).
- Why the measurer tracks 24 of the 25 flagged deform bones on the 98-bone files.
- Interactive behaviour; the Mixamo add-on's own Python (never run; the file's constraints and drivers were used as they are). The foot-roll cursor and the toe-roll mechanism were not posed.
- Mirror pairs beyond the count of 0 of 8 (the cause was not looked at).
- Correctness of the rig against Mixamo's own skinning: not part of this test.

## Files

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)

All in `engines/mixamo/`:
- `ENGINE_REPORT.md` (this file)
- `truth\mixamo__<subject>.json` (final, verified), `truth\mixamo__<subject>.draft.json` (unverified drafts, 5 files), `truth\verify_<subject>.json`, `truth\sweep_<subject>.json`, `truth\dump_biped_light.json`, `dump_biped_heavy.json`, `dump_body_male_realistic.json`
- `results\mM_mixamo__<subject>.json`, `_resp.npz`, `scoreM_mM_mixamo__<subject>.json`, `summary_mM_mixamo__biped_light.txt`, repeat run `mM2_mixamo__biped_light*`
- `logs\` run, verify and sweep logs
- `code\` copy of the shared code (frozen files unchanged, hashes verified), plus new: `make_truth_mixamo.py`, `sweep_valid.py`, `dump_drivers.py`, `show_dump.py`, `verify.sh`, `reverify.sh`; `run_one.sh`, `run_set.sh` paths changed to this folder.
