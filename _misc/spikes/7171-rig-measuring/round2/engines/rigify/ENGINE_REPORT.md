# Engine report: Rigify, frozen measurer on 11 files

Build `5.4.0 Alpha daac4b00d943`. Frozen files hash-checked before and after (`code/frozen/SHA256.txt`, all OK). Every run: background mode, `--factory-startup`, own user-resources folder, rig unchanged (`unchanged True`), no dependency-cycle lines in any log, right armature chosen (`RIG ...`, never `META ...`). The three round 1 files were re-run in this folder (tag `e1`): response arrays bit-identical to the preparation run (max difference 0.0).

## Summary

- The measurer ran on 11 Rigify files (3 prepared, 8 new): 4 human bodies, a dog, a bird with wings, a digitigrade leg, a leg, a hand, a head. Total computing time under 1 minute; the biggest file (706 bones, 144 weighted deform bones) took 17 s.
- **Humans (22 joints): 21, 21, 20, 20 of 22 strict** (`biped_light`, `biped_heavy`, `body_male_realistic`, `body_female_stylized`). The misses are the same two joints on every body: `spine1` (the truth says no own control, the measurer names the world `root`) and, on the two real bodies only, `hips` (truth `torso`, measured `root`). The score depends a little on the body (through a pivot threshold) and mostly on the template.
- **Fingers (30 joints per human, scored separately): 28/28 scorable on heavy, 30/30 on both bodies.** Two fingertip bones on `biped_heavy` have no weights, so the measurer cannot see them.
- **Non-human: dog 21 of 30, bird 21 of 28, digitigrade leg 4 of 4, leg 3 of 4 (4 of 4 any route), hand 17 of 17, head 3 of 5.** The dog and bird misses are the tail chain and the rear trunk, not the limbs: every limb joint, wing joint and finger is right.
- **IK ends found on every limb (4 of 4 on bipeds and the dog, 2 of 2 bird, 1 of 1 legs). IK/FK switch property found on every limb. Poles: 0 of all (0/4 humans, 0/4 dog, 0/2 bird, 0/1 legs).** Body control is right where there is a torso (6 of 6) and wrong on the 4 parts without one (leg, digitigrade, hand, head: the measurer always names one).
- The earlier pass mark (no hand correction) is not met on any file. Hand corrections (list size minus A any route): 1, 1, 2, 2 on humans; 9 dog; 7 bird; 0 digitigrade; 0 leg (any route); 0 hand; 2 head.
- The posing check overturned 8 of the 36 claims in my first draft of the dog table (3 spine controls named wrong, 4 IK foot controls, and one "no control" claim); see section 4.
- A change I would propose is in section 6; it was not applied to any score.

## 1. Table (strict = measured best control equals the verified `primary`; valid = primary or posing-verified `valid`; any route = also a control valid in the IK route; in qual = truth control is in the measurer's qualifying list)

Cost is evaluations / seconds in the measurer (without Blender start-up). The poles column counts the table's pole controls found as `pole` candidates in any state.

| file | joints scored | strict | valid | any route | in qual | IK ends | poles | IK/FK switches | body control | cost |
|---|---|---|---|---|---|---|---|---|---|---|
| `biped_light` (22 human) | 22 | 21 | 21 | 21 | 21 | 4/4 | 0/4 | 4/4 | right (`torso`) | 2690 / 3.1 s |
| `biped_heavy` (22 human) | 22 | 21 | 21 | 21 | 21 | 4/4 | 0/4 | 4/4 | right | 3281 / 5.8 s |
| `body_male_realistic` | 22 | 20 | 20 | 20 | 21 | 4/4 | 0/4 | 4/4 | right | 4866 / 16.7 s |
| `body_female_stylized` | 22 | 20 | 20 | 20 | 21 | 4/4 | 0/4 | 4/4 | right | 4844 / 15.0 s |
| fingers `biped_heavy` | 30 (2 have no weighted bone) | 28 | 28 | 28 | 28 | n/a | n/a | n/a | n/a | same run |
| fingers `body_male_realistic` | 30 | 30 | 30 | 30 | 30 | n/a | n/a | n/a | n/a | same run |
| fingers `body_female_stylized` | 30 | 30 | 30 | 30 | 30 | n/a | n/a | n/a | n/a | same run |
| `quad_dog` (list `quad`) | 30 | 21 | 21 | 21 | 27 | 4/4 | 0/4 | 4/4 | right | 2675 / 3.9 s |
| `wing_bird` | 28 | 21 | 21 | 21 | 27 | 2/2 | 0/2 | 2/2 | right | 1323 / 1.5 s |
| `leg_single` | 4 | 3 | 3 | 4 | 4 | 1/1 | 0/1 | 1/1 | wrong (names `thigh_fk.L`, truth none) | 365 / 0.2 s |
| `leg_digitigrade` | 4 | 4 | 4 | 4 | 4 | 1/1 | 0/1 | 1/1 | wrong (`thigh_fk.L`) | 300 / 0.2 s |
| `hand_realistic` | 17 (forearm, hand, 15 finger joints) | 17 | 17 | 17 | 17 | none | none | none | wrong (`forearm.L`) | 165 / 0.1 s |
| `head_stylized` | 5 (chest stub, neck, neck2, head, jaw) | 3 | 3 | 3 | 3 | none | none | none | wrong (`head`) | 1334 / 1.6 s |

Scores of different subject types are not added together. Counts that go with each score: `biped_*`/bodies: 22 joints, 1 joint with truth null (`spine1`), 0 sharing a bone; dog and bird: 30 and 28 joints, 1 with truth null each (`neck2`), 0 sharing a bone; leg and digitigrade: 4 joints, 0 null; hand: 17 joints; head: 5 joints, 1 null (`neck2`).

Per-file score files: `results/scoreM_mF_*.json`; plain text: `results/scores_final.txt`; what the measurer printed per file: `results/summary_mF_*.txt`.

Preparation numbers I re-checked: `biped_light` 21 of 22 (old-convention table 18 of 22), poles 0 of 4, IK/FK 4 of 4. They reproduce here.

## 2. Truth tables

`truth/rigify__<id>.json` are the final tables. Method: draft written from the rig dump (bones, heads and tails, parents, constraints, collections, custom properties, the Rigify UI text where present) before any posing and before opening any measurer output for that file; then the posing check (`code/verify_truth2.py verify`); then a sweep that poses every visible control on every free rotation axis in an all-FK and an all-IK state (`verify_truth2.py sweep`) and adds what the draft missed by a fixed rule (`code/finalize_sweep.py`: passes on 2 or more axes in the FK state becomes `valid`; one axis, or any pass in the IK state, becomes `partial`). The strict column does not depend on the sweep, only on `primary`.

For the dog I wrote the draft (`truth/rigify__quad_dog__draft_v1.json`) before opening its result. Drafts and posing outputs are kept (`*__draft*.json`, `*_v2.json`, `results/vf_*.json`, `results/vf2_*.json`, `results/sweep*_*.json`).

### 2.1 The two prepared tables, checked again

- `biped_light` (27 primary claims, 13 rejects): re-posed with rotation steps 0.1 and 0.4 rad (default 0.2), IK/pole translation 0.1 m, and every non-claimed switch changed (`neck_follow`, `head_follow` = 1, `FK_limb_follow` = 1, `IK_parent` = 0 on legs). **0 verdict changes of 50 checks at both settings**, all 8 IK-end and pole checks still pass. The table holds.
- `leg_single` reproduced by the new tool (all 4 primary claims, `thigh_ik.L` still rejected).
- What the checks cannot see, found while doing this: (a) the table had `valid: []` everywhere. The sweep finds controls that also pass the definition (for example `spine_fk.003` turns the clavicle on all axes and the upper arm on X; `torso` turns the thigh on X and Z). 63 were added to `biped_light` (see `sweep_added` fields). They do not change the strict score. (b) The "nothing upstream" test uses deform ancestors only. In Rigify the limbs hang on `ORG-` bones, so for arms and legs the test sees no ancestors and cannot reject anything. The tolerance 8 % of height is about 13 cm on a 1.6 m body, so a spine control passes as "own control" of a shoulder bone. Both make `valid` lenient, not `primary`. (c) The definition ("turns about its own head") is wrong for reversed chains, see 2.2.

### 2.2 Where the definition did not fit (truth table questions)

- **Tail chain of the quadruped template** (`DEF-spine` to `DEF-spine.003`): the bones are parented from the tip towards the body, and the control chain points away from the body. The control `spine.003` turns `DEF-spine.003` about the bone's tail end, not its head. I added two optional fields to a joint, `"pivot": "tail"` and an explicit `"upstream"` list, in my copy of the posing tool; with them the tail claims pass.
- **Rear trunk of the quadruped** (`DEF-spine.004` to `.007`): the same reversal. Posing shows `spine_fk.00N` turns `DEF-spine.00N` (not `N+1`, which my draft read from the spans) about its tail end, and carries the segments behind it.
- **Jaw** (`head_stylized`): `jaw_master` is the control that hinges the jaw; it turns `DEF-jaw` about the far end of the bone. With the tail pivot it passes. The secondary chin control `jaw` also turns the bone 1:1 but about its own head (the chin), which is anatomically wrong but passes the plain definition. I chose `jaw_master` as primary from the control name and the collection (`Face` against `Face (Secondary)`); two valid answers exist.
- **Parts that are small** (head, hand): 8 % of height is 2 to 3 cm, so `root` passes as valid for some joints. Recorded as `valid` by the sweep rule, not meaningful.

## 3. Misses and their causes

The cause classes are the four used in the run plan: M = fault of the measurer's rules, E = property of the engine the method cannot see with scripts off, T = truth table question, U = unknown. Counts are joints.

| file | joint | truth | measured | cause |
|---|---|---|---|---|
| all 4 humans | `spine1` (`DEF-spine.001`) | none | `root` (35 to 144 bones move) | M: the whole-body control passes ratio and pivot tests for this bone, and the measurer has no test that the bone's deform parent stays still. Truth: every control that turns it also turns `DEF-spine`. Same finding as the earlier experiment (spines without own controls). |
| male, female bodies | `hips` (`DEF-spine`) | `torso` | `root` | M: both `root` (Z twist) and `torso` pass; the measurer prefers a pivot below 1 % of height, and `root` is at 4.4 mm and 2.9 mm on the two bodies but 20 mm on `biped_light`, where `torso` wins. The result depends on where the pelvis sits relative to the world Z axis. Truth control is in the qualifying list (rank 2). Also partly T: the posing check lets `root` pass the hips on Z only (partial). |
| dog `tail1..4` | spine.003, .002, .001, spine | tail control chain | `tweak_spine.003`, `hips`, `spine_fk.005`, `spine.003` | M: rotating a control about the bone's long axis (twist) gives ratio 1.0 and pivot 0 for any bone lying on that axis, so a chain control, a hip control or a tweak control qualifies on its twist channel. `tail1` and `tail4` have the truth control in the qualifying list (rank 4 and 11); `tail2`, `tail3` do not. Also state: `hips` and `spine_fk.005` are reported at state 1 (all switches flipped, known defect). |
| dog `spine1..4` (`DEF-spine.004..007`) | `spine_fk.004..007` | `torso` | M: `torso` carries all, passes the pivot tolerance (60 mm = 7 % of height), and the measurer ranks "carries children" first. Truth control is in the qualifying list at ranks 4, 6, 5, 8. Not helped by T: my first draft named the wrong controls (off by one) for these. |
| dog `neck2` | none | `neck` | M: `neck` turns `DEF-spine.010` 1.0 by carrying it, with `DEF-spine.009` turning by the same amount (ancestor test missing). |
| bird `tail1`, `tail4` | spine.003, spine | `tweak_spine.003`, `spine.001` | M: same twist cause. |
| bird `spine1..4`, `neck2` | as dog | `torso`, `neck` | M: as dog. |
| head `neck2` | none | `neck` | M: as dog. |
| head `jaw` | `jaw_master` | `jaw` | T: two valid answers (see 2.2). |
| `leg_single` `toe` | `toe_fk.L` (FK primary) | `toe_ik.L` | T: the toe has a control in each route, the measurer returned the IK one at the IK state; counted right in the any-route column. |
| `biped_heavy` fingertips `pinky3` L and R | `f_pinky.03.*` | not tracked | E/rig: no weights on those two deform bones from the automatic weighting, nothing to measure. Counted as wrong in the raw score (28 of 30); 28 of 28 scorable. |
| every file with IK | poles | pole controls | not found | E: `pole_vector` drives the **mute** of the second IK constraint (`IK.001`, with the pole target, mute driven by the property), not an influence. The measurer only flips properties that change an influence, so the pole is never switched on. No script involved; the drivers are plain (see 4). With `pole_vector` on, the pole controls pass the posing check on all 8 limbs except the bird, where the end moves by 0.152 against a limit of 0.15 (marginal, kept). |
| every file | false IK ends | none | `foot_tweak.*`, `shin_tweak.*`, `front_shin_tweak.*`, `forearm_tweak.*`, `foot_spin_ik.*` | M: known false positives; they appear in all files (dog 8, bird 4, legs 2 to 3). |
| parts without torso (4 files) | body control | none | `thigh_fk.L`, `forearm.L`, `head` | M: the measurer always names one. |

Not a miss but worth knowing: on the dog and bird, the limb joints (thigh, shin, foot, toe, front limbs, shoulder, wings, wing base, head, neck, spine5) are all right strictly (21 of 30 and 21 of 28 are exactly those). All misses are in the tail and the rear trunk plus the neck's second segment. On the humans, neither fingers nor limbs miss.

What the earlier experiment found, and whether it repeats: untuned rigs 17 to 19 of 22 (here 20 to 21, on a rig type the experiment already had); failure causes "helpers ranked first" (tweak controls on tail: yes), "parent/twin controls" (torso, root, hips: yes, the main cause), "world-space targets" (poles: yes, 0 of all), "spines without own controls" (`spine1`: yes). Control valid in 189 of 198 joints: here the truth control is in the qualifying list for 21/22, 21/22, 21/22, 21/22 (humans) and 27/30 and 27/28 (dog, bird): the same level.

## 4. Draft claims overturned by posing

My drafts were read from the rig; the check then ran.

| file | primary claims in draft | overturned | what |
|---|---|---|---|
| `quad_dog` | 36 | 7 (+1 null claim) | 3 spine controls (`spine_fk.004..006` read from spans, truth `spine_fk.004..007` for `DEF-spine.004..007`), 4 IK foot controls (`foot_ik.*`, `front_foot_ik.*` turn the paw segment by 0.4 or move its ancestors, so the IK route has no own control for `foot`); `spine1` "no control" was wrong |
| `wing_bird` | 30 | 5 (+1 null claim) | same 3 spine, 2 IK foot; `spine1` null wrong |
| `leg_digitigrade` | 6 | 1 | IK foot |
| `biped_heavy`, 2 bodies | 27 each (copied from the verified `biped_light` table) | 0 | the same template, same bone names |
| `hand_realistic` | 17 | 0 | |
| `head_stylized` | 5 | 0 of 4 plain claims; `jaw_master` failed the plain definition and only passed after the pivot rule (2.2) | |
| `biped_light` (preparation) | 31 | 5 | as in the preparation report |

Total about 18 of about 190 primary claims (10 %) overturned. A table written by reading the rig is wrong in a tenth of its claims, which supports posing every claim. The two tables copied from `biped_light` carried over unchanged to three other human files (0 disagreements out of 27 primary claims each time), as expected; the dog table did not carry over to the bird without the same two corrections.

## 5. Engine facts (for the rig description)

All names are from the dumps in `dumps/` and the posing checks; "works with scripts off" means: measured in these runs (scripts disabled, Python-function drivers not available).

- **IK/FK switch.** Custom property `IK_FK` (float, 0 = IK, 1 = FK, default 0, so rigs ship in IK) on the pose bone `upper_arm_parent.L/R` (arms) and `thigh_parent.L/R` (legs), on the quadruped front legs `front_thigh_parent.L/R`. Found by the measurer on every limb and it changes constraint influences. It works with scripts off: all 89 drivers on the biped are `SUM` (40) or scripted with simple expressions of the form `var == N` (49); none calls a Python function. Posing confirms it: in the default (IK) state the FK control `upper_arm_fk.L` turns no deform bone; with `IK_FK` = 1 it turns the upper arm 1:1.
- **Other limb properties on the same bone:** `IK_Stretch` (1.0 default), `pole_vector` (bool, default False), `FK_limb_follow` (0), `IK_parent` (parent space of the IK end, default 1), `pole_parent` (default 6 on arms, 3 on biped legs, 6 on dog legs; 1 on the digitigrade leg). `torso` carries `neck_follow` (0.5), `head_follow` (0), `tail_follow` (0) on the quadruped, `torso_parent` (1 = Root). Face rigs add `eyes_follow`, `mouth_lock`; fingers `finger_curve` on the `*_master` controls.
- **Stretch.** IK is on with stretch by default (`IK_Stretch` = 1.0, the IK constraint has `use_stretch`). It is turned off by setting `IK_Stretch` to 0 on the same `*_parent` bone. FK limbs do not stretch.
- **Pole handling.** Two IK constraints on the second limb bone (`MCH-forearm_ik.L`): `IK` (no pole, active) and `IK.001` (pole target `upper_arm_ik_target.L`, muted by default). `pole_vector` = 1 un-mutes the second. The pole control (`upper_arm_ik_target.L`, `thigh_ik_target.L`, `front_thigh_ik_target.L`) is therefore dead in the shipped state. Poles have a parent switch `pole_parent` and a `VIS_*_ik_pole.*` line bone (not a control).
- **IK end controls.** `hand_ik.L/R`, `foot_ik.L/R` (humans), `foot_ik.*` and `front_foot_ik.*` (quadruped). Heel/rocker control `foot_heel_ik.*`, ankle spin `foot_spin_ik.*` on humans, `toe_ik.*` on humans, one shared `toe.*` (FK and IK collections) on the quadruped. `thigh_ik.*`/`upper_arm_ik.*` (IK root) have locked rotation and move the chain root slightly; they are not own controls of the thigh or upper arm (posing: ratio 0.05).
- **Spine.** Not one control per joint. Humans (`biped_light`): `torso` (moves the whole body, parent of `hips`, `chest`; the only control that turns the pelvis bone on all three axes), `hips` (twist only), `chest` (turns spine2 and spine3 by half; rejected), `spine_fk`, `spine_fk.001/.002/.003` (FK controls; in collection `Torso (Tweak)`, visible by default; `spine_fk.002` turns `DEF-spine.002` on two axes, `spine_fk.003` turns `DEF-spine.003` on three), `neck`, `head` (own controls), `tweak_spine*` (twist only). `DEF-spine.001` has no own control. Gains are 1 on the controls that pass (neck turns `DEF-spine.004` 1:1 and carries the second neck segment); `chest` shows gain 0.5 (half to each of two segments); on the dog's tail control chain a rotation of `spine.003` produces 4 times the rotation at the tail tip (copy-rotation stacked down the chain, gain 4.0, 3.0, 2.0, 1.0 along `DEF-spine`, `.001`, `.002`, `.003`), so a joint-wise control is `spine.00N` per segment but its effect adds up. Quadruped: the trunk is reversed in the rear half (see 2.2); `hips` and `chest` are pivot controls at the same place (head at `DEF-spine.008`), `spine_fk.004..007` rear, `spine_fk.008` front, `neck` and `head`.
- **Root and body controls.** `root` (world root, collection `Root`, moves everything including IK targets), `torso` (body, parent `MCH-torso.parent`; `torso_parent` switches between None and Root). The measurer's body ranking puts `torso` first and `root` second, as truth.
- **Parent and follow switches:** `IK_parent` and `pole_parent` (enumerated parent spaces, driven by `var == N`), `FK_limb_follow`, `torso_parent`, `neck_follow`, `head_follow`, `tail_follow`. 14 of 18 measurer switch candidates change an influence on `biped_light`; the dog has 19 candidates, 15 flip; bird 11 and 9.
- **Fingers and face.** Fingers (`biped_heavy`, bodies): five digits per hand, `f_<digit>.0k.<side>` (`thumb.0k.<side>`) own controls in `Fingers (Detail)`, `*_master.*` controls per finger in `Fingers`, `palm.<side>`. All 30 finger joints per human have the detail control as strict primary, and the measurer found all of them (28 of 28 on heavy). Rigs in the three body files also carry the face rig (706 bones, 160 deform): not scored; jaw only on the head file.
- **Wings and chains:** wings are plain FK chains (`wing_base.*`, `wing.01..03.*`, `limbs.simple_tentacle`); every wing joint is right. No IK.
- **Hidden helpers:** collections `ORG`, `MCH`, `DEF` are hidden; `torso (Tweak)` and `Spine (Tweak)` are visible in the shipped files.

## 6. Cross-subject comparison

- **Template effect.** The four human files share one template, and 21 of 22 ± 1 joints are right on each; the miss set is `spine1` plus, on two of four bodies, `hips`. The finger template scores 28 of 28 scorable to 30 of 30 on three bodies. The quadruped template scores 21 of 30 and 21 of 28 on two different animals, with the same causes in the same joints (tail chain, rear trunk, `neck2`). The part files (leg, hand, head) score at or near the full list for the joints that the template makes simple.
- **Body effect.** The only body-dependent item found: `hips` flips from `torso` to `root` on the two real bodies because `root`'s pivot is below the measurer's 1 % threshold there and above it on `biped_light` (data in 3). The same measurer rule, different proportions. Nothing else changes between the four humans (same 20 or 21 joints right, same joints wrong). `biped_heavy` (clothes, heavy weights, fingers) is the same as `biped_light` on the 22 joints.
- Comparison of engines was not made here. A statement that a score "depends on the engine" would need another engine on the same body; this report covers Rigify only.

### Proposal, not applied

The three largest miss groups (`spine1`, `neck2`, rear trunk and tail) share one missing test: the measurer lets a control qualify for a bone when the bone's deform parent turns by the same amount, or when the turn is about the bone's own long axis (twist). A rule "the control must leave the nearest weighted parent unmoved on the axis in question, and a twist-only pass is a partial pass" would remove the `spine1`, `neck2` and tail misses and the `root`-for-`hips` flip on this engine. Evidence: the posing check applies exactly this and gives the truth tables above. It has not been run, and would have to be tested on a rig not scored here before it counts. It would not fix the rear trunk (the carrying `torso`) alone; the ranking "carries children first" would have to give way to the ancestor test.

## 7. What was not checked

- Any engine other than Rigify; the cross-engine row for `biped_light` is for the reviewers.
- `biped_tail`, `leg_pair`, `quad_horse`, `wing_dragon`, `foot_realistic`, `head_animation_realistic`, `body_female_realistic`, `body_male_stylized` (round 3 per the plan, not run).
- Face joints (jaw only on `head_stylized`; eyes and lips on the 706-bone bodies), toes of the foot file, the breast and pelvis helper bones.
- My own bias: the table, the posing tool and the sweep were all written by the same person (me); a second person with other steps should re-pose a sample. Done only for `biped_light` (0.1 and 0.4 rad and other switch states, 0 changes).
- The pole controls of the dog, bird and digitigrade legs were posed once with `pole_vector` on (bird marginal on both sides); not at other steps.
- Mirror-pair scoring, any interactive behaviour (undo, modified flag), a test of the measurer's `ik_fk` states on the quadruped beyond the three IK states in the table, the weight effect (automatic weights, real meshes) apart from the two pinky tip bones with no weights.
- Whether the `IK_FK` switch of the quadruped front leg behaves with scripts off beyond what the posing sweeps show (FK and IK states give different responses, so it works).
- The cost model of the run plan: measured 0.1 s to 16.7 s for the 11 files, in line with the plan's estimate for Rigify (the 706-bone bodies took 15 to 17 s, plan said 22 s to 66 s).

## 8. Files

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)

All in `engines/rigify/`.
- `ENGINE_REPORT.md` (this file).
- `truth/`: final tables `rigify__<id>.json` (22-joint humans, `*__fingers.json`, dog, bird, leg, digitigrade, hand, head), `prep_rigify__*` (preparation tables), `*__draft*.json` and `*__v2.json` (unverified drafts and the corrected drafts).
- `results/`: `mF_*.json`, `mF_*_resp.npz` (measurer output), `e1_*` (repeat run), `scoreM_mF_*.json`, `scores_final.txt`, `table.md`, `summary_mF_*.txt`, `vf_*.json` and `vf2_*.json` (posing checks), `sweep*_*.json` (sweeps).
- `logs/`: run logs and posing logs. `dumps/`: rig dumps (bones, constraints, collections, properties).
- `code/`: wrapper and scorer copies, `verify_truth2.py` (posing check with step, extra switch states, tail pivot, sweep), `finalize_sweep.py`, `make_draft_quad.py`, `make_draft_misc.py`, `make_draft_fingers.py`, `port_human.py`, `cand_by_head.py`, `show_dump.py`, `vf_fails.py`, `dump_drivers.py`, `make_table.py`, `bf.sh`; `code/frozen/` untouched.
