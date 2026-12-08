# Engine report: Auto-Rig Pro 3.72.37 (`arp`), frozen measurer on the controlled master file

Build `5.4.0 Alpha daac4b00d943`. Frozen files checked against `code/frozen/SHA256.txt` before and after: all five match.
Add-on not installed, no script run: every number below comes from the generated rigs as stored in the split files (drivers with simple expressions still evaluate).
Each file was measured once (no repeat run, so determinism was not re-checked here). All ten runs: `rig ARP RIG ...` chosen (the only armature in each ARP file, so no metarig risk), rig unchanged `True`, no `Dependency cycle` lines.

## Summary

- Ten files measured and scored against posing-verified truth tables: `biped_light`, `leg_single` (round 1), then `biped_heavy`, `body_male_realistic`, `body_female_stylized`, `leg_digitigrade`, `hand_realistic`, `head_stylized`, `wing_bird`, `quad_dog`.
- **Joint scores (the control that turns each joint) are high.** All four human bodies: 22 of 22 strict (21 real joints plus one virtual joint, see below). Bird 43 of 43, dog 25 of 26, hand 18 of 19, single and digitigrade leg 3 of 4, head 3 of 5. Total 7 joints missed, 5 of them are truth-table questions, one is a helper bone ranked first, one has no weighted bone.
- **Limb IK is not found: IK end controls 0 of 27 limbs on every file.** Cause is a rule of the measurer (it builds the IK chain from deform-bone parents; ARP deform bones are a flat, constraint-driven set). Poles are found 4 of 4 on the humans but only 2 of 4 on bird and dog, 0 of 1 on the digitigrade leg.
- **Body control is wrong on every file where the table has one (6 of 6 subjects with a torso) and the measurer also names one on the 4 parts without a torso.** It names the world roots `c_traj` (or `c_pos`); the table says `c_root_master.x`. This is partly a truth question (ARP's IK targets are world-space, so `c_root_master.x` never carries the whole character).
- **IK/FK switch `ik_fk_switch` is found on all limbs (4 of 4 on humans, bird, dog; 1 of 1 on leg/hand files) and works with scripts off** (checked by posing, section Engine facts).
- The score does not depend on the body (four human files identical), it depends on the template (human, quadruped, bird, single parts).
- Draft truth claims overturned by the posing check: 6 of 259 pose claims (2 %) plus 5 of 54 IK end/pole checks failed. For the three extra human files the draft was generated from the already verified `biped_light` table, so that part is not an independent test of the draft.

## Table (strict = measured best control equals truth primary; qualifying = truth control is in the measurer's qualifying list; both against the posing-verified table)

| File | Joints scored (virtual / truth null) | Strict | Qualifying | Hand corrections (joints - any route) | IK ends | IK/FK switches | Poles | Body control | Time (s) / evaluations | Pose bones / candidates |
|---|---|---|---|---|---|---|---|---|---|---|
| `arp__biped_light` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | `c_traj` (truth `c_root_master.x`) wrong | 6.5 / 3203 | 338 / 162 |
| `arp__biped_heavy` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | wrong, same | 7.0 / 3131 | 338 / 162 |
| `arp__body_male_realistic` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | wrong, same | 8.0 / 3131 | 338 / 162 |
| `arp__body_female_stylized` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | wrong, same | 6.8 / 3131 | 338 / 162 |
| `arp__leg_single` | 4 (0 / 0) | 3 | 4 | 1 | 0/1 | 1/1 | 1/1 | `c_traj` (truth none) wrong | 0.4 / 685 | 85 / 51 |
| `arp__leg_digitigrade` | 4 (0 / 0) | 3 | 4 | 1 | 0/1 | 1/1 | 0/1 | `c_traj` (truth none) wrong | 0.5 / 717 | 85 / 51 |
| `arp__hand_realistic` | 19 (0 / 0) | 18 | 18 | 1 | 0/1 | 1/1 | 1/1 | `c_traj` (truth none) wrong | 0.6 / 729 | 102 / 55 |
| `arp__head_stylized` | 5 (0 / 2) | 3 | 3 | 2 | 0/0 | 0/0 | 0/0 | `c_head.x` (truth none) wrong | 3.0 / 3480 | 229 / 188 |
| `arp__wing_bird` | 43 (0 / 0) | 43 | 43 | 0 | 0/4 | 4/4 | 2/4 | `c_traj` (truth `c_root_master.x`) wrong | 9.4 / 4457 | 319 / 193 |
| `arp__quad_dog` | 26 (0 / 0) | 25 | 26 | 1 | 0/4 | 4/4 | 2/4 | `c_traj` (truth `c_root_master.x`) wrong | 37.4 / 11377 | 500 / 314 |

Notes on the columns:
- "Virtual" on the humans: the ARP human preset has root plus two spine bones (`root.x`, `spine_01.x`, `spine_02.x`, property `rig_spine_count` 3). Joint `spine3` has no bone of its own, shares `spine_02.x`, and is scored right when the measurer returns none (frozen rule). So 21 real joints plus 1 virtual.
- "Truth null" on the head: the eyes (see misses). On the humans the null is the same virtual `spine3`.
- Strict, valid, any route and "valid + partial" are equal on every file (the measured control was either the primary or wrong).
- Time is the measurer's own total (excluding about 2 s start-up). `quad_dog` is 11377 evaluations at 3.3 ms each, 128 deform bones of which only 58 carry weights.
- Other switch properties of the table (stretch, parent, pole on/off, ...): found 9 of 25 on the humans (all 9 change a constraint influence), 4 of 14 bird, 4 of 16 dog, 1 of 4 leg, 1 of 3 hand.
- Mirror pairs: 30 pairs found on the human, but 0 of the 8 limb pairs the frozen scorer counts (it counts FK controls; the pairs found among limb controls are the IK ones `c_hand_ik`, `c_arm_ik`, `c_thigh_ik`, `c_foot_ik`, `c_toes_ik`). Not scored on the other subjects (frozen code only does the human 22). The reason why FK controls are not paired was not investigated.
- False IK ends: none on the humans; dog: four hidden helper bones (`thigh_b_ik02_dupli_001.l/.r`, `thigh_b_ik03_dupli_001.l/.r`) reported as IK ends of the front legs, and `thigh_b_ik02/03.l/.r` as poles of the hind legs. Bird: `c_hand_ik.l/.r` and `c_traj` reported as poles.
- Wrong switch state reported (the earlier defect): checked on every limb joint where the measurer was right (14 per human file, 14 bird, 16 dog, 3 per part file): 0 cases. The reported state always has the limb's switch at the value the claim needs. (Bird wing FK is the file default, so state 0 is right there.)

## Misses with causes (7 joints, all files)

| File | Joint | Truth control | Measured | Cause |
|---|---|---|---|---|
| `leg_single` | `toe` (bone `c_toes_middle1.l`) | `c_toes_fk.l` | `c_toes_middle1.l` | Truth-table question (two valid answers). The toes are five finger-like chains whose first segments are deform bones and also visible, shaped controls (collections Main + Deform, custom shape `cs_torus_04`). Rotating the bone itself turns it 1.0 about its own head. My table named `c_toes_fk.l`, which turns the whole group; the table also has to stand one bone for five toes. The truth control is the second entry in the qualifying list. |
| `leg_digitigrade` | `toe` | `c_toes_fk.l` | `c_toes_middle1.l` | Same as above. |
| `quad_dog` | `spine3` (bone `spine_03.x`) | `c_spine_03.x` | `spine_03.x` | Helper ranked first. `spine_03.x` is the hidden deform bone (collections Deform + mch_01, no custom shape); posing it turns itself 1.0 about its own head, so it is valid by the check, but unlike `c_spine_03.x` it does not carry the front legs (probe: `c_spine_03.x` also turns `thigh_*_dupli_001`, `spine_03.x` does not). The measurer's rules do not exclude hidden deform bones. Qualifying list contains the truth control. |
| `hand_realistic` | `clav` (bone `shoulder.l`) | `c_shoulder.l` | none | Rig/mesh defect: `shoulder.l` is a deform bone with no weights in this file (24 of 25 deform bones weighted), so no weighted bone exists for the joint ("no deform bone coincides"). Not a rule fault. |
| `head_stylized` | `eye_L`, `eye_R` | none (aim target) | `c_eye.l`, `c_eye.r` | Truth-table question. The eye is aimed by a DAMPED_TRACK to `c_eye_target.l/.r`; the aim target is moved, not rotated. By posing, `c_eye.l` turns its bone 1.0 on the roll axis only (pitch and yaw are overridden), so I put it in `partial`, not `valid`; the frozen strict rule gives credit for "none" only. A rotation-only measurer cannot name the aim target at all. |

No miss is "wrong switch state", "IK false positive" or "switch not found" on a scored joint. Categories: 3 truth-table questions (5 joints), 1 helper ranked first, 1 joint without weighted bone.

## Misses outside the joint score (causes)

1. **IK ends 0 of 27 limbs (fault of the measurer's rules, evidence in its data).** The IK-end rule walks up the deform-bone parent chain of the moved bone and needs at least two rotating ancestors. In the measurer's own deform table the parent index is -1 (no deform ancestor) for `hand.l`, `forearm_stretch.l`, `leg_stretch.l` on the biped, and `foot.l` has only the pass-through `c_thigh_b.l`. ARP's deform bones are parented to `c_traj`/`c_thigh_b` and follow the IK chain through constraints (COPY_ROTATION, STRETCH_TO to the IK bones), not through parents. So the chain list is always empty and `continue` skips it. The end control itself works: posing `c_hand_ik.l`, `c_foot_ik.l` (translate 0.05 m) moves the end bone with ratio 1.0 on all biped limbs (verify run). Proposal, not applied: build the chain from the moved set instead of the parent chain, or from constraint targets; evidence is this table (0 of 27, versus Rigify where the same rule found 4 of 4 because Rigify's deform bones are parented).
2. **Poles 2 of 4 on bird and dog, 0 of 1 on the digitigrade leg.** Dog hind legs: the measurer reports the hidden helpers `thigh_b_ik02/03.l/.r` as poles, and `c_leg_pole.l/.r` are not reported. Bird legs: the poles are not reported; the arm poles are (state 1). Digitigrade leg: no pole candidate; the data shows the bend caused by `c_leg_pole.l` at the measurer's step (0.0092 m) is 0.0208 rad on `leg_stretch.l`, close to the 0.02 rad limit the rule uses (the single leg has 0.0215 and is found). Cause: near-threshold, not pinned down further (not instrumented). The dog legs have `three_bones_ik` = 1.
3. **Body control.** The measurer keeps controls that carry at least 90 % of the best coverage and picks the one that drags the fewest rig bones. `c_traj` and `c_pos` carry 100 % of the 63 weighted deform bones, `c_root_master.x` 81 % (0.41 at the default IK state, 0.78 with all switches flipped) because the IK hands and feet are world-space targets (CHILD_OF `c_traj`, no parent bone) and do not follow it. So it falls under the 90 % rule. This is also a truth question: a user who wants to move the character moves `c_traj`; the table calls it a world root, following TRUTH_GUIDE.md. Both are in the ranking (`c_root_master.x` third). On the parts without a torso the table says none and the measurer always names one (as on the Rigify leg).
4. **Dog IK false positives:** the four helper bones `thigh_b_ik02/03_dupli_001.*` (hidden MCH collection) are reported as IK ends for the front legs. Same cause as 1: with no usable chain on the real ends, a helper whose deform parents rotate wins.

## Truth tables: draft against posing

Written by reading bones, constraints, collections, custom properties and drivers (dumps in `dump/`), then every claim posed (`code/verify_truth.py`, 0.2 rad, as in TRUTH_GUIDE.md), then a scan that posed every non-deform bone of the visible `Main` and `Secondary` collections against every joint (`code/verify_truth.py` mode `scan`) to fill `valid` and `partial` lists. Draft kept in `truth/draft/`.

| File | Pose claims in draft | Overturned | What |
|---|---|---|---|
| `biped_light` | 32 (27 primary, 5 reject) | 1 | `c_root_master.x` for `hips` was written as reject; it passes on the Y axis only (turns the pelvis about its head, carries everything). Moved to `partial`. Primary `c_root.x` passes on all axes. |
| `leg_single` | 7 | 0 | |
| `biped_heavy`, `body_male_realistic`, `body_female_stylized` | 32 each | 0 each | The draft was generated from the verified `biped_light` table (not independent). The same template carried, but I did not assume it: each file was posed separately, with its own scan (the scan lists differ: 39 added controls on `biped_light` and `biped_heavy`, 28 on `body_male_realistic`; these are partial/valid extras such as `c_shoulder.l` roll, they do not change a score). |
| `quad_dog` | 38 | 0 | 4 of 8 IK end/pole checks failed (the four end checks, see below). |
| `wing_bird` | 53 | 2 | `c_thigh_ik.l/.r` (written as reject for the IK thigh) turn the thigh 0.86 on one axis: moved to `partial`. |
| `leg_digitigrade` | 7 | 1 | same `c_thigh_ik.l` |
| `hand_realistic` | 21 | 0 | end check failed at 0.05 m (end follows 0.76), passes at 0.01 m (0.94): the hand is 0.1 m long, 0.05 m is out of reach. |
| `head_stylized` | 5 | 2 | `c_eye.l/.r` written as reject, pass on roll only: moved to `partial`. |

Total: 6 of 259 pose claims overturned (2 %), against 16 % on the Rigify biped draft and 5 of 31 in the preparation report. IK end/pole checks: 54 in all; 5 failed in the draft stage (the 4 dog end checks and the hand end check, the hand one is a step-size artefact). The dog end checks stay failed: the end follows with ratio 1.0, but the thigh root moves 0.33 (hind) to 0.52 (front) of the step (limit 0.2): the dog legs drag their upper segment (also at a 0.01 m step). The truth records the end/pole claims; `verification.disagreements` and `ik_limb_checks` in each `truth/*.json` show which ones did not pass.

Not tested for the draft: a second person with other steps and other switch states (0.1 and 0.4 rad); I used one pose size (0.2 rad) and the claim's own switch state. A hidden detail: the verify and scan scripts hide the meshes (bone matrices only), because the realistic body meshes made each evaluation very slow; the measurer does the same (`hide_meshes`).

## Engine facts for the rig description (Auto-Rig Pro 3.72, as stored in these files)

Bone names are for the left side; the right side ends `.r`. Humans: a two-bone arm and leg; dog/bird rigs reuse the same limb templates (the dog's front legs are named like extra hind legs: `..._dupli_001.l/.r`).

**IK/FK switch.**
- A float custom property `ik_fk_switch` on the IK end control: arm `c_hand_ik.l`, leg `c_foot_ik.l` (dog front legs `c_foot_ik_dupli_001.l`). Values 0 = IK, 1 = FK.
- Defaults: 0 (IK) for human arms and legs, dog legs, hand-file arm, leg files; 1 (FK) for the bird's wings (`c_hand_ik.l/.r`), IK for the bird's legs. The notes say the dragon's wings are IK by default (not checked here).
- It drives 26 (arm) or 40 (leg) driver channels: the influences of constraints named `locIK`, `rotFK`, `locFK`, `scaleFK` on the deform-follow bones (`arm.l`, `forearm.l`, `hand.l`, `thigh.l`, `leg.l`, `foot.l`, `toes_01.l`). The drivers are type SCRIPTED but their expressions are `var` and `1-var` (and a few others of simple arithmetic): they evaluate with scripts off. Checked by posing on `biped_light`: at the file default (IK) `c_hand_fk.l`, `c_forearm_fk.l`, `c_thigh_fk.l`, `c_foot_fk.l`, `c_toes_fk.l` turn no deform bone; with the switch at 1 they do (24 bones for `c_arm_fk.l`), and `c_hand_ik.l`/`c_foot_ik.l` turn nothing in the FK state. The rig is in IK on opening, so the FK controls are inert until the property is flipped. Not checked: the add-on's own snap operators (they are Python in the add-on).

**Stretch.**
- Limbs do not stretch by default on the humans, dog, legs: `auto_stretch` on the IK end control is 0.0 (the `autostretch` IK constraint influence, driven by it). Bird wings ship with `auto_stretch` 1.0.
- `stretch_length` (1.0) on the IK end and the FK end control (`c_hand_fk`, `c_foot_fk`) scales the whole chain (drivers on the IK helper scales and on `c_arm_fk`, `c_thigh_fk` scale).
- `c_stretch_arm.l`, `c_stretch_leg.l` (collection `Secondary`) are the mid-joint pin controls; `elbow_pin` / `leg_pin` (0.0) on them drive a COPY_LOCATION influence to the pin target `c_stretch_*_pin`. The deform bones `arm_stretch`, `forearm_stretch`, `thigh_stretch`, `leg_stretch` use STRETCH_TO to follow.

**Spine.**
- One control per spine joint with gain 1 (each turns its own deform bone 1.0 on all three axes, nothing upstream): `c_root.x` (pelvis, `root.x`), `c_spine_01.x`, `c_spine_02.x` (dog: `c_spine_03.x` too), `c_neck.x`, `c_head.x`. Humans have root + two spine bones; `rig_spine_count` is a property on the armature object (3 here).
- Hierarchy: `c_pos` > `c_traj` > `c_root_master.x` > `c_spine_01.x` > `c_spine_02.x` > (`c_shoulder.*`, `c_neck.x`); `c_root.x` is a child of `c_root_master.x`; the deform bone `root.x` copies it and carries the thigh bases `c_thigh_b.*` (turning `c_root.x` turns the pelvis and legs, not the spine, which hangs on `c_root_master.x`). Each spine control carries everything above it (children); about 14 deform bones move when `c_spine_01.x` turns.
- Posing a spine control turns the child controls with it, so "valid" lists contain only partial entries (a body root rotating about the vertical axis passes the pivot test for central joints; I put `c_pos`, `c_traj`, `c_root_master.x` in `partial`).

**Root and body controls.** `c_pos` (world placement, no parent), `c_traj` (trajectory, parent of everything including the IK targets via CHILD_OF), `c_root_master.x` (body master, carries spine/pelvis/shoulders/FK limbs but not the world-space IK targets), `c_root.x` (pelvis only). The measurer's choice `c_traj` is the one that really moves everything.

**Poles.** `c_arms_pole.l`, `c_leg_pole.l` (no parent bone, two CHILD_OF constraints; the custom property `pole_parent` (default 1) is on the pole bone and drives the influence of the constraint `Child Of_local`: it chooses between following the foot/root and following `c_traj`). The pole is always on (the IK constraint has the pole target), no pole on/off property was found (only `pole_parent`). The pole angle of the IK constraint is driven by the Y rotation of `c_arm_ik.l` / `c_thigh_ik.l` (the control at the chain root); on the biped these controls turn the bone only 0.07 to 0.09 (IK-route non-control), on the digitigrade leg 0.86 on the Y axis (the bird leg passes on Y too; ratio not read).

**Parent/follow switches.** `c_head.x[head_free]` (1 = free, drives the Child Of influence of `head_scale_fix.x`: follow the neck or `c_traj`), `c_shoulder.l[arm_twist]` (twist), `c_foot_ik.l[fix_roll]`, `c_hand_fk.l[fingers_grasp]` and the per-digit `bend_all` on the `c_<digit>1_base.l`/`c_thumb1_base.l` (finger curl, driven with the scale X of the digit controls).

**Fingers.** `c_<digit>1.l`, `c_<digit>2.l`, `c_<digit>3.l` with `<digit>` in thumb, index, middle, ring, pinky. Digit 2 and 3 are deform and control in one bone; digit 1 has a separate deform bone (`pinky1.l`) parented to the control. The hand file's 15 finger joints scored 15 of 15. Curl is a negative X rotation (per notes). Face controls (`c_lips_*`, `c_eyelid_*`, `c_eyebrow_*`, `c_jawbone.x`, ...): only the jaw and eyes were looked at. The jaw control is moved, not rotated (rotation passes only on one axis, 14 deform bones move); the eyes are aimed by `c_eye_target.l/.r` (DAMPED_TRACK). Foot: `c_foot_ik` plus foot roll cursor `c_foot_roll_cursor`, toe `c_toes_ik`, `c_toes_fk`.

**Skeleton structure that matters to the method.** Deform bones are many and flat: `thigh_twist` (upper half, head at the hip), `thigh_stretch` (lower half), `leg_stretch`, `leg_twist`, `foot`, `toes_01` (human), `c_arm_twist_offset` (upper arm head), `arm_stretch`, `forearm_stretch`, `forearm_twist`, `hand`; they are parented to `c_traj` or helper bones and follow the deform-follow bones by constraints. On the biped 63 of 72 deform bones carry weights; the joint bones above were all weighted. Quadrupeds mix limb bones and face bones (dog: 128 deform, 58 weighted).

## Across the subjects of this engine

- Human bodies (`biped_light`, `biped_heavy`, `body_male_realistic`, `body_female_stylized`): identical result, 22/22 strict, IK ends 0/4, poles 4/4, switches 4/4, same wrong body control. The score depends on the template and not on the body in these four. The bodies have the same rig (338 bones, same names); only meshes and weights differ (63 to 69 weighted deform bones).
- Parts and animals use other templates and show the template-specific effects: toe handling (leg files), no shoulder weights (hand file), hidden deform helper on a dog spine, eye aim (head file). The body was not varied for the animals, so "depends on the animal" cannot be separated from "depends on the template" there.
- Only one engine was run in this folder; whether the result is a property of ARP or of the method is for the cross-engine table of the reviewers.

## What was not checked

- `wing_dragon`, `quad_horse`, `biped_tail`, `leg_pair`, `foot_realistic`, `head_animation_realistic`, `body_female_realistic`, `body_male_stylized` (not run). The dragon's IK-default wings are only taken from the notes.
- A second person re-posing with other step sizes and switch states; the pole claims were posed only at 0.05 m (and 0.01 m for the hand and dog).
- Whether the score changes with other weights (automatic, not cleaned, in every file).
- Repeat-run determinism and cycle effects were not re-measured (single run per file; no `Dependency cycle` lines).
- ARP's own Python (snap IK/FK, pole follow, the UI panel) and everything driven by it; drivers with complex expressions (none found in `biped_light`: all SCRIPTED drivers are simple arithmetic; the other files' driver dumps were not listed expression by expression).
- Face controls beyond the jaw and eyes; the jaw opening (a translation, not a rotation) is not tested by this check.
- Why FK controls are not mirror-paired by the measurer (IK controls are).
- Interactive behaviour (undo, modified flag).

## Files (under `engines/arp/`)

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)

- `ENGINE_REPORT.md` (this file)
- `truth/arp__<subject>.json` (final tables, with `verification` and `ik_limb_checks`), `truth/draft/` (unverified drafts and the verify results), `truth/scan_arp__<subject>.json` (scan of every visible control against every joint), `truth/verify_arp__biped_light.json`
- `results/mF_arp__<subject>.json` and `_resp.npz` (measurer output), `results/scoreM_mF_arp__<subject>.json`, `results/summary_mF_arp__<subject>.txt`, `results/table_mF.json` (the table above as data)
- `logs/` (run, verify, scan logs; `logs/runset_round2.txt`), `dump/` (bone and driver dumps of the rigs)
- `code/`: copy of the frozen measurer (`code/frozen/`, unchanged), the wrapper and scorer copies, `make_truth_arp_human.py`, `make_truth_arp_leg.py`, `make_truth_arp_spec.py`, `verify_truth.py` (copy with a `scan` mode, meshes hidden and a `VERIFY_STEP` variable added), `merge_scan.py`, `finish_truth.sh`, `report_table.py`, `dump_drv.py`, `listrig.py`, `dparents.py`, and the shell wrappers.
