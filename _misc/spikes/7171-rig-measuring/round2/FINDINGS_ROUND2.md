# Measuring a rig to find its controls, second test: findings (#7171)

Second test of the rig measurer. The first test is in the folder above this one (`../FINDINGS.md`; its numbered "defects" are cited in section 3.4). Date: 8 December 2026.
This file is the reviewed summary. The per-engine reports, the independent reviews and the truth tables are in this folder and say more. Every figure here can be traced through `SOURCES.md`. Edits made to the copied files are listed in `EDITS.md`.

Terms used throughout:

- **Measurer**: the program from the first test. It nudges each control a little, records which deform bones move, restores the rig, and reports which control turns which joint.
- **IK target**: the control at the end of an IK chain (the hand or foot control that the chain follows).
- **Pole**: the control that aims the knee or elbow of an IK chain.
- **Body control**: the control that moves the torso and leaves planted feet where they are.
- **World root**: the control that moves the whole rig, including IK targets.
- **Strict**: the measurer's single best control for a joint equals the control the truth table names as primary.
- **Any route**: the measured control is the primary or a posing-verified valid control in either the FK or the IK route of the limb.
- **Qualifying list**: the (up to 12) controls the measurer says pass its 1:1 test in any switch state. "Truth control in the qualifying list" counts joints where the right control is on that list.
- **Hand correction**: something the user has to change by hand in the description the measurer produces. Examples: a wrong joint control, a missing IK target or pole, a wrong body control. "Joints to correct" counts only joint controls: joints whose measured control is wrong, or is a valid control an animator cannot select (a hidden or deform bone). It can therefore be larger than 22 minus any route (CloudRig 7 against 3, Mixamo 4 against 2).
- **Switch state**: the measurer measures every control in the file's default state ("state 0") and again with every switch it found flipped at once ("state 1", the all-switches-flipped state). It reports, per joint, the state in which the control worked.
- **1:1 test**: the measurer's test that a nudge of a control turns a deform bone by about the same angle (0.8 to 1.25 times), about a point near the bone's head.
- **Reversed chain**: a chain whose controls turn each bone about its far end (the bone's tail), as in Rigify's lower spine and its quadruped tail; reading it forward or reversed changes which control counts as the joint's own.
- **Scripts off**: the measured runs, with no script run and no add-on loaded.
- Rigify and CloudRig name bones by role: `DEF-` deform bones, `ORG-` copies of the metarig bones, `MCH-` hidden mechanism bones; CloudRig's `STR-` bones are hidden stretch helpers.

## 1. Short answer

- **What the test set out to learn.** The first test mixed engine and body, and had no Auto-Rig Pro or CloudRig base rigs. This test uses one controlled file: the same bodies rigged by five engines (Rigify, Auto-Rig Pro, CloudRig, Rig Creator, and the Mixamo add-on's control rig). The measurer was not changed.
- **The score follows the rig template, not the body.** Within one engine the human bodies give the same joint score, except one CloudRig body that is 3 joints lower (section 4). On the same light biped the five engines give 12 to 21 joints right out of 22 (Rig Creator 12 or 14 depending on how its clavicle is read; Auto-Rig Pro 21 of its 21 real joints) (section 3).
- **The joint score flatters the result.** On the light biped as stored, the joints to correct by hand are 0 to 7 per engine (Rig Creator: 10 to 14 in the state its add-on would set, section 8), and the full list is longer. Auto-Rig Pro needs 0 joint corrections and 5 other corrections (body control and four IK targets); in addition 12 of its 21 joints are reported in an over-flipped switch state, which its reviewer did not count. Rigify has 1 joint (2 if `spine_fk` is required for the hips) plus 20 other items, 10 of which are joints reported in that over-flipped state. CloudRig has 7 joints plus 2 IK targets, 4 poles, 11 false IK targets, 40 false poles and 14 missing switch properties.
- **The pass mark of the first test is not met.** That pass mark was: arms, legs and spine found with no hand correction on four of five test rigs. On the light biped one rig of five meets it on joints alone (Auto-Rig Pro, 21 of 21 real joints, and the same on its other three human files). Counting IK targets, poles and the body control as well, as this test does, no rig meets it: Auto-Rig Pro still needs its body control and four IK targets corrected.
- **The misses traced so far point to a small number of rules of the measurer** (section 5; some causes are only partly confirmed by the reviews):
  - left/right pairs searched only in the default state;
  - all switches flipped together;
  - nudges in one direction only;
  - the IK chain taken from deform-bone parents;
  - no use of visibility or control shapes;
  - a preference for a pivot near the joint, with no check that the parent stays still;
  - a fixed pole threshold;
  - a switch finder that follows only influence drivers;
  - switches stored outside bones;
  - a body control always named;
  - one-axis passes accepted.
  Each rule has a proposed fix. Some were tried offline on these same files, several were not run at all, and none was tested on a rig it was not tuned on, so none is a result. Three proposals were shown to hurt on other files: dropping the opposite-sense test, the parent-stays-still rule on reversed chains, and the stricter whole-body rule (B). Two more are mixed: the one-axis rule (A) and the Rigify reviewer's twist-only rule each lose 1 to 2 joints on other files, and building IK chains from geometry breaks FK answers when applied to the whole deform tree.
- **The reviews overturned parts of every tester report** (section 3.2). Rigify strict 21 became 20. Auto-Rig Pro's "0 hand corrections" became 5. The Auto-Rig Pro body-control miss was a measurer fault, not a table question. The Mixamo body control was right, not wrong.
- **The verification had its own faults** (section 6). The shared posing check accepts a one-axis pass. Its "nothing upstream" test is empty where deform bones are not parented to each other. Side lists filled by scanning are unreliable. Draft truth tables were overturned by posing in 0 % to 16 % of their claims, depending on engine and file (testers' counts; some zeros come from drafts that passed only because the check accepts one passing axis, or from drafts written after probe scans).
- **Rig Creator stores two states** (section 8). The constraint state in the file is FK, and the stored property values are IK. Its IK/FK switch is an object-level property group that only the add-on registers. Without the add-on the measurer sees one state and finds no switch.

## 2. The test set and method

**The controlled file.** 79 rigs. The same subjects are rigged by Rigify (18 files), Auto-Rig Pro 3.72.37 (18), CloudRig 2.2.34 (18), Rig Creator 1.5.3 (18: 7 human template rigs and 11 generator chains) and the Mixamo add-on's control rig on locally built skeletons (7 human files). Subjects: light, heavy and tailed bipeds, four human bodies (real and stylized, male and female), legs, a digitigrade leg, a dog, a horse, a bird, a dragon, a hand, a foot and two heads. Weights are automatic and not cleaned. The Mixamo skeletons carry Mixamo's bone names but are not Mixamo's own skinning. 53 files were measured: 10 Rigify, 10 Auto-Rig Pro, 10 CloudRig, 18 Rig Creator and 5 Mixamo. The other 26 were not run (section 10).

**The measurer.** The frozen measurer from the first test, unchanged: `measure_frozen.py` is byte-identical to the first test's file (sha256 `5a8c264da551393b431eed8286f2af9c52c7fefd178eb97395f9035b61b0bf99`). `code/frozen/SHA256.txt` lists the first test's hashes of all five frozen files; the published copies of the other four differ only in folder-path constants (section 11). A thin wrapper (`code/run_master.py`) replaces the first test's loader and runner. It measures the file already open, picks the armature the mesh is bound to (not the metarig), passes no extra tracked bones (the first test passed 22 `ORG-` bones on its Rigify rig), and writes results to a chosen folder. Three repeat runs gave bit-identical response arrays (maximum difference 0.0) on three Rigify files, and the reviewers' reruns on every engine were also bit-identical. Every run left the rig unchanged and printed no dependency-cycle line. Computing time per file: under 1 minute on Rigify (largest 17 s), up to 37 s on Auto-Rig Pro (the dog; 27 s in the reviewer's rerun), up to 138 s on CloudRig (the 901-bone head file), 26 to 60 s per Rig Creator human file (26 to 32 s when run alone), under 5 s per Mixamo file. The CloudRig runs and the slower Rig Creator run were timed with other programs running.

**Truth before results.** For every file a truth table was written from the rig before the measurer's answers were opened. Exceptions are stated in the reports: on the Rigify light biped the format of two output items was looked at first (not the answers); the Rig Creator tester saw the measurer's list of tracked deform bones on the light biped before the table was final, ran probe scans before writing the human table, and printed four chain files' scores before adding scan entries (no score changed). The inputs were bones, parents, constraints, drivers, locks, collections, custom properties and the engine's own text. Each claim was then checked by posing, with code that does not use the measurer. The control is rotated about each free axis by 0.2 rad. The check requires that the joint bone turns by 0.8 to 1.25 of the angle, about its own head (within 8 % of the character height), and that no deform ancestor turns by more than 0.1.

**Tester and reviewer.** Each engine had one tester (ran the measurer, wrote the tables, scored) and one independent reviewer. For the light biped the reviewer wrote their own truth table from their own posing before reading the tester's table (CloudRig: before seeing any score), reran the measurer, and tried to break the tester's causes. Where they disagree, the reviewer's number is used here, and section 3.2 lists what the review overturned.

**The terms strict, any route, qualifying list and hand correction are defined at the top.**

Subject types have their own joint lists (22 for a human, 4 for a leg, about 30 for a quadruped, and so on). Scores of different subject types are never added. For non-human subjects the joint list also differs per engine, because it follows each rig's deform bones (dog: 26 on Auto-Rig Pro, 27 on CloudRig, 30 on Rigify and Rig Creator; bird: 43, 25, 28 and 28). Non-human scores are therefore not comparable across engines. "Truth null" counts joints whose truth table says they have no control of their own; the measurer is right there when it names none.

## 3. Results

### 3.1 The light biped, all five engines (reviewer-corrected)

Joints: 22 per engine. They are hips, three spine joints, neck, head, and clavicle, upper arm, forearm, hand, thigh, shin, foot and toe on both sides. Where a spine has only two bones, the third spine joint is "virtual": it shares a bone and is counted right when the measurer returns no control.

| Item | Rigify | Auto-Rig Pro | CloudRig | Rig Creator (file as stored) | Mixamo |
|---|---|---|---|---|---|
| Joints right, strict | 20 of 22 (tester 21) | 21 of 21 real joints plus 1 virtual (22 of 22 as scored) | 15 of 22, one of them virtual (`spine3`, which shares `DEF-Chest` with `spine2`) (tester 15) | 14 of 22 against the reviewer's table, 12 against the tester's (clavicle read two ways) | 18 of 22 (tester 17) |
| Joints right, any route | 21 | 22 | 19 | 20 (18 with the clavicle read as `.001`) | 20 |
| Truth control in the qualifying list | 21 (the reviewer's script gives 22 because it counts `spine1`, which has no control, as held) | 22 | 20 | 21 against the reviewer's table (19 against the tester's) | 22 |
| Joints to correct by hand | 2 (1 if `torso` is accepted for the hips) | 0 | 7 | 2 as stored (`hips`, `spine1`; 4 with the clavicle read as `.001`); 10 to 14 in the add-on's IK state (section 8) | 4 (both clavicles, both feet) |
| IK targets found | 4 of 4 | 0 of 4 | 2 of 4 | 0 of 4 | 2 of 4 |
| Poles found | 0 of 4 | 4 of 4 | 0 of 4 | 0 of 4 (4 of 4 when the rig is in its IK state) | 4 of 4 |
| IK/FK switches found | 4 of 4 | 4 of 4 | 5 of 5 (four limbs plus `Spine_ik`) | 0 of 4 | 4 of 4 |
| Body control | right (`torso`) | wrong (`c_traj`; truth `c_root_master.x`) | right (`TORSO-Spine`) | right (`Root_hip`) | right (`Ctrl_Hips`) |
| Left/right limb pairs found (of 8) | 0 | 0 | not scored (59 pairs found) | not scored (71 pairs found) | 0 |
| Other items to correct | 1 joint plus 20 others: 4 missing poles, 6 false IK targets, 10 joints reported in the all-switches-flipped state; knee/elbow aim controls not described | 5 in all: body control plus 4 IK targets (13 if mirror pairs are used); 12 of 21 joints reported in the all-switches-flipped state (not counted in the 5) | 13 on joints and limbs (7 joints, 2 IK targets, 4 poles); remove 11 false IK targets and 40 false poles; add 14 switch properties | As stored: 4 IK targets, 4 poles and 4 switches missing; false IK target `cont_spine.007`; 6 joints on a valid control outside the FK chain (optional). In the add-on's IK state: 14 joints plus 4 IK targets, 4 poles and 4 switches (proposal from the stored run); 10 joints plus 4 IK targets if measured in that state | 4 joints; 2 arm IK targets missing (the arm IK controls are listed as poles instead); 12 false IK targets; 6 false poles (3 to 6 across the five files) |

Notes on the table:

- Strict mixes two things that differ per engine. Auto-Rig Pro has exactly one visible control per joint with gain 1. Rigify and CloudRig share spine controls. The reviewer states that Auto-Rig Pro's perfect score is a property of the engine, not of the method.
- CloudRig "joints to correct" is 7 because the answers that are deform bones, hidden mechanism bones or invalid count. The pure count (22 minus any route) is 3 and treats the hidden valid bones as right, but an animator cannot select them.
- Rig Creator: the stored file's constraints are in FK and its stored property values are IK (section 8). The strict 12 against the tester's table and 14 against the reviewer's differ only in which clavicle bone is the joint (`def_shoulder_*.001` or `.002`).
- Mixamo hips: the measurer answers `Ctrl_Hips`, the designed visible main hips control, so no correction. The tester had `Ctrl_Hips_Free` as primary, which fails the posing definition on the male body (it passes on twist only). On the other four files `Ctrl_Hips_Free` passes too, so the tester's 17 is also defensible there; the reviewer chose `Ctrl_Hips` to match the Rigify convention (`torso` primary).
- Rigify "joints to correct": `spine1` (measured: the world root; should be none, or `spine_fk.001` in the reversed reading), plus `hips` if the control that reaches lower (`spine_fk`) is required instead of `torso`. Both are valid for the hips. The reviewer's lenient valid count is 21.
- Mixamo any route 20 counts the hidden helper `Foot_FK_<S>`, which passes the posing check, as valid for both feet. It is still a hand correction, so the correction count is 4, not 22 minus 20.

### 3.2 What the reviews changed

| Engine | Tester said | Review found |
|---|---|---|
| Rigify | Humans 21, 21, 20, 20 strict. The hips flip from `torso` to `root` depends on the body. | 20, 20, 20, 20. The hips primary is `spine_fk` by the truth guide's own-control rule (`TRUTH_GUIDE.md` section 2, rule 2: the control turns the joint 0.8 to 1.25 times about its own head and turns no deform ancestor), and `torso` is valid. The flip is not a body property: it depends on how far the pelvis head sits from the root bone's vertical axis, and moving `torso` by 15.6 mm flips `biped_light` to `root`. The tester read the quadruped's reversed trunk one way and the human lower spine the other way, although it is the same mechanism. One dog joint (`tail2`) has no weights and should not be scored. Knee and elbow aim controls (`thigh_ik`, `upper_arm_ik`, Y axis) were missing from the facts. |
| Auto-Rig Pro | 22 of 22 and 0 hand corrections. Body miss caused by world-space IK targets (partly a table question). "Wrong switch state: 0 cases." IK-target miss on all 27 limbs caused by the deform-parent chain rule. | 21 of 21 real joints plus one virtual. 5 hand corrections. The body miss is a measurer fault: flipping all switches also pins elbows and knees to targets, and removing those four pin drivers gives `c_root_master.x` on the biped, dog and bird. 12 of 21 real joints are reported in the all-switches state. The IK-target miss has a second cause on the arms. The mirror cause was found. The tester's four failed dog IK-target checks used the wrong chain root (a fault of the check). 37 of the tester's `valid` and `partial` entries fail an anatomical check. `head_free` values were written the wrong way round. |
| CloudRig | Arm IK-target miss caused by the 6.3 degree rest bend. Legs found by rotating `IK-Foot`. Hips, spine1 and spine2 misses caused by deform bones being candidates. Hinge, parent and pole-follow switches missed because they are scripted. | The miss depends on the nudge direction and the axis of `IK-Hand` as well as the bend. Legs are found by translating `IK-Foot` up, not by rotation. A deform-bone filter does not help (the measurer then names a hidden bone). The reviewer marks the tester's cause partly refuted and points instead to the pivot preference and the missing nothing-upstream test. That reading comes from the ranking keys; a nothing-upstream test was not run. The switches are missed because the switch finder follows only influence, mute and enable drivers, not Armature-constraint target weights. They work with scripts off. The hips have two valid answers (`HipsLower-Spine` was never tried). The male-body foot miss is isolated: a foot toed out 30.2 degrees and two acceptance limits missed by small margins. The tester's post-hoc 19, with the hidden `ROOT-` bones as valid, is confirmed by the reviewer's table, written before any score was seen. |
| Rig Creator | Strict 12 of 22, any route 18 (first table) or 20 (after a posing scan), body wrong, IK-state strict 4 of 22. | The state measured is not the rig an animator gets: the file's own stored property values are IK, pole on, stretch on. In that state the FK controls do nothing for 12 of 22 joints. The rig can be driven without the add-on (section 8). The tester's clavicle `valid` entries are the spine2 and spine3 controls. The measured body control `Root_hip` is right. The "strict 4" was scored against FK. Against the IK route it is 12. The pole nudge is the cause for 11 of 16 chain misses and not for 5 (bent legs). The hips truth control depends on the body. |
| Mixamo | Strict 17, any route 18, body wrong. The table "did not carry from the bipeds to the bodies". | Strict 18, valid 20, body right (`Ctrl_Hips` is the analogue of Rigify's `torso`). The table does carry: with one acceptance rule the primaries are the same on all five files; only the side entry `Ctrl_Hips_Free` drops out on the male body. The draft only seemed to hold on the bipeds because the check accepts one passing axis. The tester's "nearly straight arm" cause is partly confirmed: the bend matters, but the deciding factor is that the measurer nudges only in the + direction (in-memory tests on two files). The mirror cause was found. |

Reviewer-checked scope:

- The light biped for every engine.
- The Rigify light biped and dog (own tables from own posing); the other three human files rescored with the reviewer's light-biped table, not re-posed (the male body also re-measured); the bird swept but not re-tabled.
- The four Auto-Rig Pro human files (rescored).
- The four CloudRig human files.
- Rig Creator: the light biped (own table, re-posed, measurer rerun in the stored, IK and FK states); the other six human files rescored from the tester's runs, not re-posed; the FK primaries of the chain files `quad_dog` and `wing_dragon` re-posed; poles on the seven limb chain files re-measured at larger steps.
- All five Mixamo files.

Everything else below rests on the tester's table only and is marked.

### 3.3 Other subjects, tester's numbers

Each engine has its own table. "Reviewer" says what the reviewer checked for that row. Strict, any route and qualifying columns are against the tester's truth table.

Columns: Joints = joints in the list (in brackets: joints with no own control in the truth table, "truth null", and joints that share a bone, "virtual"); Strict, Any route, Qualifying as defined at the top; IK targets, Poles, Switches = found of present; Body control = right or wrong against the truth table; Reviewer = what the reviewer checked on that file.

**Rigify** (10 files). "None" in the last column means no reviewer table.

| File | Joints | Strict | Any route | Qualifying | IK targets | Poles | Switches | Body control | Reviewer |
|---|---|---|---|---|---|---|---|---|---|
| `biped_light` | 22 | 21 | 21 | 21 | 4/4 | 0/4 | 4/4 | right | strict 20 |
| `biped_heavy` | 22 | 21 | 21 | 21 | 4/4 | 0/4 | 4/4 | right | strict 20 (rescored, not re-posed) |
| `body_male_realistic` | 22 | 20 | 20 | 21 | 4/4 | 0/4 | 4/4 | right | strict 20 (rescored and re-measured, not re-posed) |
| `body_female_stylized` | 22 | 20 | 20 | 21 | 4/4 | 0/4 | 4/4 | right | strict 20 (rescored, not re-posed) |
| fingers, `biped_heavy` | 30 (28 scorable) | 28 | 28 | 28 | n/a | n/a | n/a | n/a | none |
| fingers, male and female bodies | 30 each | 30, 30 | 30, 30 | 30, 30 | n/a | n/a | n/a | n/a | none |
| `quad_dog` | 30 | 21 | 21 | 27 | 4/4 | 0/4 | 4/4 | right | strict 20 (rear trunk read reversed, as the tester did; `chest` as chest primary) or 21 (rear trunk read forward); `tail2` has no weights, 29 scorable joints |
| `wing_bird` | 28 | 21 | 21 | 27 | 2/2 | 0/2 | 2/2 | right | sweep only, not re-tabled |
| `leg_single` | 4 | 3 | 4 | 4 | 1/1 | 0/1 | 1/1 | wrong (no torso) | none |
| `leg_digitigrade` | 4 | 4 | 4 | 4 | 1/1 | 0/1 | 1/1 | wrong | none |
| `hand_realistic` | 17 | 17 | 17 | 17 | none | none | none | wrong | none |
| `head_stylized` | 5 | 3 | 3 | 3 | none | none | none | wrong | none |

**Auto-Rig Pro** (10 files). IK targets are 0 on every file (0 of 27 limbs).

| File | Joints (virtual / truth null) | Strict | Qualifying | Joints to correct, tester | IK targets | Poles | Switches | Body control | Reviewer |
|---|---|---|---|---|---|---|---|---|---|
| `biped_light` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | wrong | joint score confirmed, hand corrections 5 |
| `biped_heavy` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | wrong | rescored with the light-biped table (not posed): joint score confirmed, hand corrections 5 |
| `body_male_realistic` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | wrong | rescored with the light-biped table (not posed): joint score confirmed, hand corrections 5 |
| `body_female_stylized` | 22 (1 / 1) | 22 | 22 | 0 | 0/4 | 4/4 | 4/4 | wrong | rescored with the light-biped table (not posed): joint score confirmed, hand corrections 5 |
| `leg_single` | 4 | 3 | 4 | 1 | 0/1 | 1/1 | 1/1 | wrong | none |
| `leg_digitigrade` | 4 | 3 | 4 | 1 | 0/1 | 0/1 | 1/1 | wrong | none |
| `hand_realistic` | 19 | 18 | 18 | 1 | 0/1 | 1/1 | 1/1 | wrong | none |
| `head_stylized` | 5 (0 / 2) | 3 | 3 | 2 | 0/0 | 0/0 | 0/0 | wrong | none |
| `wing_bird` | 43 | 43 | 43 | 0 | 0/4 | 2/4 | 4/4 | wrong | none |
| `quad_dog` | 26 | 25 | 26 | 1 | 0/4 | 2/4 | 4/4 | wrong | none |

Any route equals strict on every file (tester). Joints to correct counts joint controls only; IK targets, poles and the body control come on top. False IK targets: none on the humans, 4 hidden helpers on the dog. False poles: 4 helpers on the dog; `c_hand_ik.l/.r` and `c_traj` on the bird.

**CloudRig** (10 files).

| File | Joints | Strict | Any route | Qualifying | IK targets | Poles | Switches | Body control | Reviewer |
|---|---|---|---|---|---|---|---|---|---|
| `leg_single` | 4 | 3 | 3 | 4 | 1/1 | 0/1 | 1/1 | wrong | re-posed, holds |
| `biped_light` | 22 (2 truth null, 1 shares a bone) | 15 | 15 | 20 | 2/4 | 0/4 | 5/5 | right | strict 15, valid 19, any route 19 |
| `biped_heavy` | 22 | 15 | 15 | 20 | 2/4 | 0/4 | 5/5 | right | strict 15, valid 19, any route 19 |
| `body_male_realistic` | 22 | 12 | 12 | 17 | 4/4 | 0/4 | 5/5 | right | strict 12, valid 16, any route 17, qualifying 16 (17 with `TORSO-Spine` as hips), joints to fix 10 |
| `body_female_stylized` | 22 | 15 | 15 | 20 | 4/4 | 0/4 | 5/5 | right | strict 15, valid 19, any route 19 |
| `leg_digitigrade` | 4 | 3 | 3 | 4 | 1/1 | 0/1 | 1/1 | wrong | none (same rig as `leg_single`) |
| `quad_dog` | 27 (2 truth null) | 20 | 20 | 23 | 4/4 | 0/4 | 5/5 | right | none |
| `wing_bird` | 25 (2 truth null) | 18 | 18 | 23 | 4/4 | 0/4 | 5/5 | right | none |
| `hand_realistic` | 18 | 17 | 17 | 18 | 1/1 | 0/1 | 1/1 | wrong | none |
| `head_stylized` (neck and head only) | 2 | 2 | 2 | 2 | 0/0 | 0/0 | 0/0 | wrong | none |

**Rig Creator, human template** (7 files, 962 bones, stored state). The scores are the same on all seven bodies. The answers are the same except at `spine1`, which gets `Root_hip` instead of `Root_move` on the two male bodies (wrong either way).

| File | Joints (null) | Strict | Any route, tester's two tables | Qualifying | IK targets | Poles | Switches | Body (truth `Root_move`) |
|---|---|---|---|---|---|---|---|---|
| each of `biped_light`, `biped_heavy`, `biped_tail`, `body_male_realistic`, `body_female_realistic`, `body_female_stylized`, `body_male_stylized` | 22 (3) | 12 | 18 / 20 | 19 | 0/4 | 0/4 | 0/4 | `Root_hip`, scored wrong by the tester, right by the reviewer |

The reviewer rescored the tester's runs on all seven bodies with the table written for the light biped (not re-posed per body): 14 strict, 20 any route and 21 in the qualifying list on every body. The hips primary of that table passes on twist only on `body_female_realistic` and `body_male_stylized` (section 4); the measurer misses the hips on every body either way.

**Rig Creator, generator chains** (11 files). The joint list is every deform bone. No switches exist. The reviewer re-posed the FK primaries of `quad_dog` (22 of 22 pass) and `wing_dragon` (44 of 44 pass) and re-measured poles at larger steps (section 5.7). The rest is the tester's.

| File | Joints (null) | Strict = any route | Qualifying | IK targets | Poles | Body control |
|---|---|---|---|---|---|---|
| `leg_single` | 4 (2) | 2 | 4 | 1/1 | 0/1 | wrong |
| `leg_pair` | 9 (4) | 5 | 9 | 2/2 | 0/2 | right |
| `leg_digitigrade` | 4 (2) | 2 | 4 | 1/1 | 0/1 | wrong |
| `quad_dog` | 30 (8) | 22 | 30 | 4/4 | 0/4 | right |
| `quad_horse` | 30 (8) | 22 | 30 | 4/4 | 0/4 | right |
| `wing_bird` | 28 (4) | 24 | 28 | 2/2 | 0/2 | right |
| `wing_dragon` | 52 (8) | 44 | 52 | 4/4 | 2/4 | right |
| `hand_realistic` | 21 (0) | 21 | 21 | no IK | none | wrong |
| `foot_realistic` | 12 (0) | 12 | 12 | no IK | none | wrong |
| `head_stylized` | 4 (0) | 4 | 4 | no IK | none | wrong |
| `head_animation_realistic` | 4 (0) | 4 | 4 | no IK | none | wrong |

Chain pattern: every FK chain joint is right (144 of 144), every IK-solved thigh and shin is wrong (36 of 36), and every IK target is right (18 of 18). The body control is wrong on the six parts without a torso (`leg_single`, `leg_digitigrade`, `hand_realistic`, `foot_realistic` and both heads) and right on the five with one. (The tester's text says five; the tester's table shows six.)

**Mixamo** (5 files). No non-human file exists for this engine. All five are in the reviewer's scope.

| File | Joints | Strict, tester / reviewer | Any route, tester / reviewer | Qualifying | IK targets | Poles | Switches | Body control, tester / reviewer |
|---|---|---|---|---|---|---|---|---|
| `biped_light` | 22 | 17 / 18 | 18 / 20 | 22 | 2/4 | 4/4 | 4/4 | wrong / right |
| `biped_heavy` | 22 | 17 / 18 | 18 / 20 | 22 | 2/4 | 4/4 | 4/4 | wrong / right |
| `biped_tail` | 22 | 17 / 18 | 18 / 20 | 22 | 2/4 | 4/4 | 4/4 | wrong / right |
| `body_male_realistic` | 22 | 17 / 18 | 18 / 20 | 22 | 4/4 | 4/4 | 4/4 | wrong / right |
| `body_female_stylized` | 22 | 17 / 18 | 18 / 20 | 22 | 4/4 | 4/4 | 4/4 | wrong / right |

### 3.4 Continuity with the first test

| Item | First test | Second test |
|---|---|---|
| Joints right, untuned rigs | 17 to 19 of 22 | 12 to 21 of 22 on one body, depending on the engine |
| Truth control passes the measured test | 189 of 198 joints | 19 to 22 of 22 on the light biped (qualifying list) |
| Wrong switch state reported (all switches flipped) | defect 1 | seen again on the light biped: Rigify 10 joints, Auto-Rig Pro 12 of 21, CloudRig 13 of 22 (result file only); Mixamo's FK arm answers are all at that state (tester only) |
| Pole switch never flipped | defect 3 | seen again on Rigify (`pole_vector` drives a mute) |
| False IK targets | defect 4 (spine and neck leaning) | seen on every engine here, mostly tweak and mechanism bones |
| Switches it cannot see | defect 2 | seen again on CloudRig, Rigify, Auto-Rig Pro and Rig Creator |
| Mirror pairs 0 of 8 | defect 10 | 0 of 8 on Rigify, Auto-Rig Pro and Mixamo |
| Spines without an own control | seen | Rigify (`spine1` in the forward reading; read reversed, `spine_fk.001` is its control), CloudRig (`spine1`, `spine2`), Rig Creator (`spine1`) |
| Mixamo skeleton | plain skeleton, no hand correction | Mixamo add-on control rig on the same naming: 4 joint corrections; the deform bones are no longer controls (tester's comparison) |
| Pass mark (arms, legs and spine with no hand correction on four of five rigs) | not met (only the plain Mixamo skeleton) | not met: on joints alone 1 of 5 light-biped rigs (Auto-Rig Pro); counting IK targets and the body control, 0 of 5 |

## 4. Body against template

**The score follows the template.** The same measurer on the same body gives 12 to 21 right on the light biped across engines. Within one engine the human bodies agree, or differ by up to three joints. Equal scores can hide different answers: on Rigify the measured hips control is `torso` on two bodies and `root` on the other two, and both count as misses against the reviewer's table.

| Engine | Strict on the human bodies (reviewer) | Spread |
|---|---|---|
| Rigify | 20, 20, 20, 20 (light, heavy, male, female) | 0 |
| Auto-Rig Pro | 22, 22, 22, 22 (21 of 21 real joints plus 1 virtual) | 0 |
| CloudRig | 15, 15, 12, 15 | 3, on the male body only |
| Rig Creator | 12 or 14 on all seven (clavicle read as `.001` or `.002`; six bodies rescored, not re-posed) | 0 |
| Mixamo | 18 on all five | 0 |

Mixamo has one template, one add-on version and only human files (three bipeds and two bodies), so its row says nothing about other skeletons.

The weights differ per body. On Auto-Rig Pro there are 63 weighted deform bones on the light biped and 69 on the others. Only the evaluation count changes (3203 against 3131), not any answer. "The score depends on the template" is supported by the same body under five engines. "It depends on the body" would need the same engine on a second body to change, and that happens only in the cases below.

**Exceptions and their causes.** None needs a different rig. In each case a fixed threshold or tie-break, of the measurer or of the posing check, meets a rest pose that differs per body (toe-out, elbow bend, pivot distance from the joint).

- **Rigify, hips.** The tester saw `torso` on the light and heavy biped and `root` on the two body files. The reviewer showed it depends on how far the pelvis head sits from the root bone's vertical axis, against 1 % of height. The figures are 20.0 mm against 17.9 mm on the light biped and 4.4 mm against 16.7 mm on the male body. Moving `torso` by 15.6 mm flips the light biped to `root`. Moving it 16 mm flips the male body back. Moving the whole object changes nothing. A 10 mm sideways move of `torso` also flips `spine1` from `root` to `torso`. Two of the 22 answers change with 1 to 2 cm of rest-pose difference.
- **CloudRig, male foot and hand.** The male body is toed out 30.2 degrees (light biped 0.0, female 18.0). `FK-Foot` then misses two acceptance limits of the measurer by small margins: the agreement between the nudge axis and the bone's turn axis (0.886, limit 0.9) and the share of the turn that is rigid (tolerance 0.259, limit 0.25; `axis_min` and `rigid_tol` in `measure_frozen.py`). One hand (`hand_L` only) is a tie in the count of moved bones (116 against 115). The same count goes the other way on the heavy biped (114 against 115).
- **CloudRig, hips truth.** `HipsLower-Spine` turns the pelvis about a point 7.3 % of the height from its head on the light biped and 9.5 % on the male body, against the posing check's 8 %. So the truth table's hips primary is `HipsLower-Spine` on three bodies and `TORSO-Spine` on the male. No score changes: the measurer answers `DEF-Hips` on all four.
- **CloudRig and Mixamo, arm IK targets.** CloudRig finds both arm IK targets on the male and female bodies (4 of 4 IK targets in all) and neither on the light and heavy bipeds (2 of 4, legs only). Mixamo finds 4 of 4 on the two body files (`body_male_realistic`, `body_female_stylized`) and 2 of 4 on the three T-pose bipeds. In the reviewers' in-memory tests (two Mixamo files, CloudRig's light biped) the deciding factor is the orientation of the hand control's axes relative to the shoulder-to-hand line, together with the elbow bend (section 5.3).
- **Mixamo, hips (truth table only, not the measurer).** The designed waist pivot of `Ctrl_Hips_Free` sits 0.070 (light), 0.072 (female) and 0.092 (male) of the height from the hips head, around the posing check's 0.08 limit. It passes on all axes on the light and female bodies and on twist only on the male body. The measurer answers `Ctrl_Hips` on all five files, and the reviewer's strict score (18) is the same on all five.
- **Rig Creator, hips and spine1.** The hips truth control `rot_spine_DOWN.002` (not the bone named `hips`) turns the pelvis about a point 0.072 of the height from its head on the light and heavy biped. On `body_female_realistic` and `body_male_stylized` the point is 0.089 to 0.090, and the control passes on twist only. The wrong answer for `spine1` is `Root_move` on the three bipeds and the two female bodies and `Root_hip` on `body_male_realistic` and `body_male_stylized` (pivot 15.0 mm on the light, heavy and tailed bipeds, 1.1 to 4.4 mm on the bodies). Both are wrong.

**Animals.** For the dog and bird the same Rigify template gives the same causes in the same regions (tail chain, rear trunk, second neck segment; the dog misses all four tail joints, the bird two). This is the tester's reading; the bird was not re-tabled by the reviewer. The body was not varied for animals, so "depends on the animal" cannot be separated from "depends on the template" there.

## 5. Why the measurer misses

Grouped by rule of the measurer. Each entry gives the engines it was seen on, the evidence, and the fix tried or proposed. **Every fix below was designed or tuned on these files. None is a result.** "Offline" means the fix was run on saved responses, not inside the measurer. Where two sources give different numbers for the same variant and neither corrects the other, both are stated.

### 5.1 Left/right pairs are searched only in the default state

- **Seen on:** Rigify, Auto-Rig Pro and Mixamo (0 of 8 limb pairs found on all three). CloudRig and Rig Creator find pairs (59 and 71) but were not scored.
- **Evidence:** the pair finder uses the responses of state 0 only. At the file default (IK) the FK limb controls move nothing, so they cannot be paired. A second rule skips controls near the midline: the clavicle heads are 0.02 m from the symmetry plane, inside a tolerance of 0.0358 m (2 % of height on the light biped). Auto-Rig Pro finds 30 pairs in all; among the limb controls only the IK ones (5 pairs) are paired, not the FK ones. Mixamo pairs 17.
- **Fix tried (Mixamo reviewer, offline):** use all states, which gives 7 of 8 pairs on three files. Also lower the centre tolerance to 0.25 of its value, which gives 8 of 8 on all three. Rigify's 0 of 8 is likely the same cause but was not checked there. Even with the fix, the scorer needs both sides strict-right, so clavicle and foot pairs stay unscored until those misses are fixed.

### 5.2 All switches are flipped together, including pins

- **Seen on:**
  - Rigify: 10 of the light biped's joints are reported at state 1. That state also sets `IK_Stretch` to 0, `FK_limb_follow` to 1, and `neck_follow` and `head_follow` to 1.
  - Auto-Rig Pro: 12 of 21 real joints, and the body control.
  - Mixamo: the FK arm answers are all reported at state 1 (tester only, not scored separately).
  - CloudRig: in the measurer's printed output for the light biped, 13 of the 22 joints are answered at state 1 (all switches flipped, including the four `ik_stretch_*` properties). Taken from the result file; not discussed by the reviewer.
- **Evidence:** on Auto-Rig Pro the all-switches state also sets `elbow_pin` and `leg_pin` to 1. That pins the elbows and knees to targets under `c_pos`. In FK with `elbow_pin` = 1, moving `c_root_master.x` 0.05 m moves the spine and the wrist 0.050 m and the elbow 0.000 m. So `c_root_master.x` loses its coverage.
- **Diagnostic (Auto-Rig Pro reviewer):** remove the 4 pin drivers in memory. The frozen measurer then names `c_root_master.x` on the biped, the dog and the bird (share of deform bones it carries rigidly, default state / all-flipped state: biped 0.413 / 1.0, dog 0.552 / 1.0, bird 1.0 over both states). **Proposed fix, not tried as code:** score body coverage per IK/FK-only state, or never flip pin or parent properties together with IK/FK. The first test proposed instead to store the smallest set of switch flips per joint. Not tried on other engines. Risk: a rig whose body control is whole only in a state that needs a non-IK/FK switch.
- **Consequence:** on Auto-Rig Pro a description that stores the reported state for the FK controls would also turn on `elbow_pin`, `leg_pin` and `auto_stretch` and set `head_free` to 0 (reviewer).

### 5.3 Nudges only in the positive direction; the opposite-sense test

- **Seen on:** CloudRig (arm IK targets 0 of 2 on the light and heavy biped; the legs are found, 2 of 4 in all), Mixamo (2 of 4 on the three T-pose bipeds), and Auto-Rig Pro (human arms 0 of 2 even after the chain fix of 5.4).
- **Evidence:**
  - The measurer accepts an IK target only when its nudge turns the chain's two bones in opposite senses, that is, bends the chain ("the opposite-sense test").
  - The measurer nudges only + along each local axis. It tries - only when + moves nothing.
  - On the T-pose bipeds, local +Y of the hand control points down the arm, away from the shoulder. A non-stretching chain cannot follow (the hand moves 0.04 of the step).
  - The X and Z nudges swing both bones the same way, which the "opposite senses" rule rejects.
  - Legs are found because the foot control's +Z points up, toward the hip.
  - CloudRig, bend varied in memory: 6.3 and 10.9 degrees miss and 13.1 degrees and more are found. At 6.3 degrees the target is found when `IK-Hand` is turned 30 or 45 degrees. `hand_realistic` is found at 8.0 degrees and the female body at 11.2 degrees through the hand control's axis orientation, not through the bend; the reviewer marks the bend cause partly confirmed.
  - Mixamo (in memory, `biped_light` and `body_male_realistic`): on `biped_light` the arm target is missed at 6.3 to 20 degrees of bend and found at 30 and 45. Straightening the male body's arm from 17.3 to 6.3 degrees loses it (0 of 2). The same 17.3 degrees gives 0 of 2 on the biped and 2 of 2 on the male body. A nudge toward the shoulder meets the rule at every bend on both files.
  - Auto-Rig Pro (reviewer): across the arm both segments turn the same way; along the arm the hand follows 0.07 of the nudge. The bird wings miss for the same reason.
- **Fix proposed:** nudge both directions of each axis. The Mixamo reviewer's own nudge test met the rule with -Y at every bend. It is not yet run inside the measurer, and its effect on other engines is unknown.
- **Fix that hurts (dropping the opposite-sense test):** Mixamo arm IK targets become 4 of 4 on all files with no new false ones there. On the light biped of the other engines (scored against the testers' tables, before the reviews' corrections): Rigify strict 21 to 19 and false IK targets 6 to 13; CloudRig false IK targets 11 to 39; Rig Creator 1 to 7.

### 5.4 The IK chain is found from deform-bone parents

- **Seen on:** Auto-Rig Pro (0 of 27 limbs) and the Rig Creator human template (0 of 4). It works on Rigify, whose deform bones are parented. CloudRig's deform tree is also cut (at the hidden `STR-` bones), but no CloudRig miss was traced to this rule: its leg targets and the arm targets of the bent bodies are found, and the two missed arm targets have the cause in 5.3.
- **Evidence:** the rule walks up the deform-bone parent chain of the moved bone and needs at least two rotating ancestors. Auto-Rig Pro's deform bones are flat and follow the IK chain by constraints. Rig Creator's deform bones are parented to non-deform bones with no parent.
- **Fix tried (the tester's proposal, run by the Auto-Rig Pro reviewer offline on saved responses of the same files):** build the parent from geometry (the deform bone whose tail is at the bone's head). It was run on the whole deform tree; the IK-target answers do not depend on the FK part, but an IK-only version was not run as one function.
  - IK targets found went from 0 to 13 of 19 limbs (seven files rerun offline, two of them human: legs found, arms not).
  - Results on Rigify's `biped_light`, `leg_single` and `quad_dog` were identical.
  - Applied to the whole deform tree it breaks FK picks: `hips` becomes `c_traj`, `clav` becomes `c_spine_02.x`, and 17 to 19 of the bird's joints fail.
  - It adds false IK targets (the mid-joint pins, `c_foot_roll_cursor`, the dog helpers `thigh_b_ik02/03`).
  - It reports the real hand IK targets `c_hand_ik.l/.r` as poles on the human files (reviewer's result files; not discussed in the review).
  - It does not fix the near-straight arms.
  - Not tested on Rig Creator.

### 5.5 No use of visibility, selectability or control shapes

- **Seen on:**
  - CloudRig: hidden `ROOT-UpperArm.*` and `ROOT-Thigh.*` chosen over the visible FK controls (4 of the 7 joint misses per human); hidden `IK-M-Hand` on the male body; deform bones used as their own control (3 joints).
  - Mixamo: hidden `Foot_FK_<S>` gives the same response as the visible `Ctrl_Foot_FK_<S>` (both feet).
  - Auto-Rig Pro: hidden deform bone `spine_03.x` on the dog.
  - Rig Creator: 36 of 36 IK thigh and shin answers are shapeless helpers; false IK target `cont_spine.007`.
  - Rigify: 6 false IK targets on the light and heavy biped (`foot_spin_ik`, `forearm_tweak`, `shin_tweak`, both sides), 7 on the male and female bodies (`chest` as well), dog 8 and bird 4 (`foot_tweak`, `shin_tweak`, on the dog also `front_foot_tweak`, `front_shin_tweak`). These are visible, shaped animator controls, so a visibility or shape rule would not remove them.
  - False IK targets and poles per file: CloudRig 11 to 25 and 23 to 76; Mixamo 12 and 3 to 6.
- **Evidence:** the candidate set is every pose bone. CloudRig's light biped has no custom shapes (0 of 242 bones; 24 of 452 on the male), so a shape tie-breaker does nothing there. On Rig Creator's `leg_pair` the working controls are shapeless or have no parent, so a filter on shape and parent would remove them. On CloudRig the hidden `ROOT-UpperArm` and `ROOT-Thigh` win because they pass on three channels and the FK controls on two: the counter-rotate constraint cuts the FK twist reaching the deform bone to 0.10, and the measurer ranks more passing channels first.
- **Fix tried (offline):**
  - A visible-collection filter on CloudRig adds 4 strict on every human (15 to 19; male 12 to 16). On the light biped of the other engines (scored against the testers' tables, before the reviews' corrections): Rigify 21 to 21, Auto-Rig Pro 22 to 22, Rig Creator 12 to 12, Mixamo 17 to 19.
  - A deform-bone filter alone adds nothing on CloudRig, because the measurer then names the hidden `P-STR-Hips`. Both filters together still name `HIP-Spine` for hips, spine1 and spine2.
  - The Mixamo reviewer's visible-shape rule (prefer a visible control with a custom shape before comparing moved-bone counts) fixes both feet on all five files. It changes nothing on the light biped of the other four engines.
  - Risks: a file saved with its control collections hidden would lose its controls. The first test found that visibility is session state, not rig design.

### 5.6 A pivot near the joint is preferred, and nothing checks that the parent stays still

- **Seen on:** Rigify (`spine1` gets the world root on all humans; the hips flip; dog tail and rear trunk; `neck2`), CloudRig (hips, `spine1`, `spine2`), Mixamo (both clavicles get `Ctrl_Spine2`, pivot 101 to 116 mm from the shoulder head), Rig Creator (`spine1` gets a whole-body root; hips get `Root_hip`).
- **Evidence:** a control that carries the whole body passes the 1:1 and pivot tests for a bone, and nothing tests that the bone's deform parent stays still. On CloudRig the measurer ranks a pivot within 1 % of height before the channel count. `TORSO-Spine` pivots 65 mm from the hips head and `HipsLower-Spine` 130 mm.
- **Fix tried, the parent-stays-still rule (P1: the nearest tracked deform parent must turn by less than 0.1 of the step), offline.**
  - Rigify reviewer, scored against the tester's tables (baseline 21, 21, 20, 20): humans 22, 22, 21, 21; `quad_dog` 21 to 22; `wing_bird` 21 to 20 (one worse); `head_stylized` 3 to 4; other files unchanged. The parent-stays-still rule with the twist-only rule gives 22 on all four humans against those tables. Against the reviewer's own tables (baseline 20 on every human) the proposal gives 21 of 22 strict and 22 valid on the humans, and the dog 25 of 30 (rear trunk read forward) or 21 of 30 (read reversed).
  - It removes the truth control from the qualifying list on reversed chains (dog 28 to 24, bird 28 to 22 in the reviewer's count, which counts a joint with no control as held; the tester's count for the frozen measurer is 27 on both). Rigify's tail deform bones are parented from the tip toward the body, so the designed control turns the "parent" 2 to 3 times.
  - It does nothing for limbs that hang on `ORG-` bones, or for rigs whose deform bones are parented flat.
  - Mixamo reviewer's P1: both clavicles right on all five files (strict +2). On the light biped of the other engines (scored against the testers' tables, before the reviews' corrections): Rigify 21 to 21 (qualifying 21 to 22), Auto-Rig Pro 22 to 22, CloudRig 15 to 15, Rig Creator 12 to 12.
  - The two reviewers built P1 differently and give different Rigify figures. Both are stated.
- **Fix that hurts (the whole-body rule, B; Rig Creator reviewer):** the one-axis rule (A, 5.11) plus "reject a control that moves 95 % or more of the tracked bones and also moves bones outside the joint's own subtree". Rig Creator human stored 14 to 15 and IK state 21 of 22. Elsewhere (scored against the testers' tables, before the reviews' corrections): heads lose 3 (Rigify), 2 (Auto-Rig Pro) and 2 (CloudRig); hands lose 1 each; Rigify's heavy biped loses 1. An unrestricted version broke the root joint of every chain file.
- **Proposed, not run:** a nothing-upstream test before the pivot preference (CloudRig reviewer).

### 5.7 A fixed pole threshold

- **Seen on:** CloudRig (poles 0 of 4; 0 on all 9 files with a limb), Rig Creator chains (2 of 18), Auto-Rig Pro (2 of 4 on bird and dog, 0 of 1 on the digitigrade leg; only the digitigrade miss is near the threshold, and the tester did not pin that cause down; on the dog hind legs hidden helpers are reported as poles instead, and the bird-leg miss has no stated cause). Mixamo finds all 4 on all five files; its poles are always on in IK. Why its poles are found at a 6.3 degree arm bend where CloudRig's are not was not checked.
- **Evidence:**
  - The pole step is 1 % of height and the rule needs the chain to bend by 0.02 rad.
  - CloudRig: the measurer's pole step (1.8 cm on the light biped) turns the IK chain by 0.0345 rad, mostly as twist about the shoulder-to-hand line. A counter-rotate constraint (influence 0.9) removes 90 % of that twist, so the deform bones turn 0.004 rad. (The tester's own check, with a 5 cm step, measured 0.007 to 0.012 rad.) With the elbow bent in memory, poles were found at 74 degrees (0.023 rad) and not at 24, 37 or 52 degrees (0.0085 to 0.017 rad). The reviewer puts the bend needed near 60 to 74 degrees.
  - Rig Creator's nudge bends the dog by 0.0087 rad.
  - Auto-Rig Pro: 0.0208 rad on the digitigrade leg (not found), 0.0215 on the single leg (found).
- **Fix tried (Rig Creator reviewer): the frozen measurer rerun with larger translation steps through its own `loc_frac` setting (default 1 % of height), code unchanged.** Poles found on the 18 chain limbs: 2 at 1 %, 6 at 2 %, 13 at 3 % and 13 at 5 %.
  - Costs: from 2 %, the shapeless pole parent `cont_ik_*.002` is reported as a pole on every rig. On the horse the IK target is also reported as a pole. On `leg_pair` the body control changes from right to wrong.
  - It cannot fix 5 limbs (digitigrade leg, horse and dragon hind legs): the knee moves 0.156 to 0.334 of the nudge, above the 0.15 limit. This also explains the tester's "unknown" for the dragon hind legs.
- **Proposed:** scale the threshold to the step, or bend the chain with the found IK target before testing poles (CloudRig reviewer). Let an IK target that does not move at all close the chain.

### 5.8 The switch finder follows only drivers on influence, mute or enable, and flips only those that change an influence

- **Seen on:**
  - Rigify: `pole_vector` drives the mutes of both IK constraints (`IK` without a pole, `IK.001` with the pole target, swapped by the switch) and the hiding of the pole control, so poles are 0 of all. `IK_parent`, `pole_parent` and `torso_parent` act through `SWITCH_PARENT` target weights.
  - CloudRig: 14 properties on the light biped (6 hinge, 4 parent, 4 pole follow) drive Armature-constraint target weights.
  - Auto-Rig Pro: found 9 of 25 other switches on the humans; the `pole_parent` driver path is malformed and unparsable.
  - Rig Creator: see 5.9.
- **Evidence:** the measurer's switch record shows `changes_influence` false for all four Rigify `pole_vector` properties. With `pole_vector` on, the pole controls pass the posing check on the light biped (reviewer) and, in the tester's check, on 6 of the 8 non-human limbs (dog, digitigrade leg, single leg). On the bird's two legs the end moves 0.152 against a limit of 0.15, a marginal fail the tester kept. CloudRig's drivers are scripted but simple (`1-abs(parent-0)`), and they evaluate with scripts off. The cause is the finder's path rule, not scripts.
- **Fix proposed (not run):** follow every driver to what it writes. Try every integer value of an integer switch (`ik_parents_*` has four).

### 5.9 Switches stored outside bone properties

- **Seen on:** the Rig Creator human template (0 of 4 switches; 250 of 250 drivers invalid without the add-on). Rigify and CloudRig keep all switches on bones, so this rule did not matter there.
- **Evidence:** the property lives in a group on the armature object (`RGC_Armature_GrupsProps[0].arm_ik_fk_L`), registered by the add-on. The measurer's switch finder accepts only driver paths of the form `["prop"]` (a top-level custom property) and `pose.bones["bone"]["prop"]`. A property inside a group (`RGC_Armature_GrupsProps[0].arm_ik_fk_L`, or the raw form `["RGC_Armature_GrupsProps"][0]["arm_ik_fk_L"]`) is not accepted.
- **Fix tried (Rig Creator reviewer):** register a stand-in property group of the same name, declaring the keys stored in the file, then reopen the file, or rewrite the driver paths to the raw ID-property path. Both give 229 of 250 drivers valid. The other 21 point at constraints that do not exist in the file. Not implemented in the measurer. Both options have side effects (a class named after a third-party add-on's group, or edited driver data). The 21 drivers would be invalid with the add-on too. With either fix the frozen measurer still finds 0 switches (see the path rule above).

### 5.10 A body control is always named, even on parts without a torso

- **Seen on:** Rigify 4 files (`thigh_fk.L`, `forearm.L`, `head`), Auto-Rig Pro 4 (`c_traj`, `c_head.x`), CloudRig 4 (`FK-Thigh.L`, `ROOT-UpperArm.L`, `FK-Head`), Rig Creator 6 of 11 chain files.
- **Fix proposed:** report none. The Rig Creator tester and reviewer agree. Not tested.

### 5.11 One-axis passes are accepted

- **Seen on:** Rig Creator chains (36 of 36 IK thigh and shin answers: a shapeless helper that turns the bone about its twist axis only, `cont_ik_<b>.002` and `ik_<b>.002`); Rigify (the tail chain, and twist-only `root` for `hips`); CloudRig (deform bones that keep their twist under Stretch To).
- **Fix tried, the one-axis rule (A: reject a one-axis pass of a control that fails on the other axes), Rig Creator reviewer, offline:**
  - Rig Creator chains +36: all IK thigh and shin answered "none", no other joint changes. Rig Creator human IK state 12 to 18.
  - Other engines (strict, scored against the testers' tables, before the reviews' corrections): Rigify `wing_bird` 21 to 19, Auto-Rig Pro `head_stylized` 3 to 2, CloudRig `quad_dog` 20 to 22, `wing_bird` 18 to 19, `biped_heavy` 15 to 16. All other tested files unchanged. It helps here and is mixed elsewhere.
  - Rigify reviewer's twist-only rule (rank twist-only controls last, or never return them), scored against the tester's tables: never returned gives humans 21, 21, 21, 21 but `wing_bird` 21 to 19 (two worse) and the dog unchanged. Combined with the parent-stays-still rule: 22 on all four humans, dog 22, bird 20.

### 5.12 The deform bone itself is a candidate, and helpers tie with the control

- **Seen on:** CloudRig (`DEF-Hips`, `DEF-Spine`, `DEF-Chest` named for hips, spine1 and spine2 on every human, the dog and the bird), Mixamo (a hidden MCH child of the control), Auto-Rig Pro (hidden deform `spine_03.x`).
- **Evidence and fix:** see 5.5. A deform bone rotated by itself does turn itself 1:1, so the tester's observation holds, but the reviewer marks the tester's cause partly refuted: removing deform bones does not help. The reviewer points to the ranking rule of 5.6. A fix for that rule was not run on CloudRig.

## 6. What the verification itself got wrong

- **The shared posing check accepts a one-axis pass.** A claim passes when one axis passes.
  - Mixamo: `Ctrl_Hips_Free` was accepted on the male body with `axes_ok` Y (twist only). The foot IK control on the bipeds was accepted on X only, by a geometric coincidence.
  - Rig Creator: `rot_spine_DOWN.002` was accepted on two bodies where it passes twist only.
  - Rigify: sweep entries passing on one axis are recorded as partial, but three dog tail primaries (`spine.002`, `spine.001`, `spine`) pass on X only and were kept as primary.
  - A claim should need its two bend axes.
- **The "nothing upstream" test is empty where deform bones are not parented to each other.**
  - The top deform bone of each Rigify limb (thigh, upper arm, clavicle) hangs on an `ORG-` bone, so the test sees no deform ancestor above the limb (the spine is invisible to it). An 8 % tolerance (about 13 cm on a 1.6 m body) lets a spine control pass as the own control of a shoulder bone.
  - Auto-Rig Pro's deform bones are flat.
  - CloudRig's deform tree is cut at the `STR-` bones.
  - Rig Creator's human deform bones have no deform parents, so the "nothing upstream" part of the check never fired.
  - The Rigify, Auto-Rig Pro, CloudRig and Rig Creator reviewers replaced the test with an anatomical list of ancestors per joint.
- **Side lists filled by scanning are not reliable.**
  - Auto-Rig Pro: 37 of the tester's `valid` and `partial` entries (36 partial, 1 valid) each turn an anatomical ancestor by 1.0. Examples: `c_neck.x` for the head and `c_root_master.x` for `spine1`.
  - Rigify: `spine_fk.003` as valid for both clavicles, `torso` as valid for both thighs, and the partial lists for clavicle, upper arm and thigh.
  - Rig Creator: the first table (101 claims) has 13 flags, 6 of them acceptable one-axis hinge primaries. The second, scan-extended table has 249 claims with 121 flags, mostly whole-body and twist-only entries. Its added clavicle `valid` entries are the spine2 and spine3 controls.
  - The `valid` and `partial` columns of these tables should not be used until re-posed with an anatomical check. They did not change any strict score.
- **Draft truth tables were overturned by posing at these rates (as the testers report them).**

| Engine | Claims in the draft | Overturned by posing |
|---|---|---|
| Rigify | `biped_light` 31; dog 36; bird 30; digitigrade 6; about 190 in all | `biped_light` 5 (16 %); dog 7 plus 1 null claim; bird 5 plus 1; digitigrade 1; about 18 of about 190 (10 %) in all, including 81 claims copied from the verified light-biped table; 18 of 125 freshly drafted claims (14 %) |
| Auto-Rig Pro | 259 pose claims; 54 IK target and pole checks | 6 of 259 pose claims (2 %); 96 of the 259, on three human files, were copied from the verified light-biped table, so the independent rate is 6 of 163 (4 %). 5 of the 54 checks failed in the draft stage: one (the hand) was a step-size artefact and four (the dog) were a fault of the check (reviewer) |
| CloudRig | 27 primary claims on `biped_light` | 3 (11 %); 1 of 2 reject entries. The 4 pole claims failed the frozen check at rest and passed a second check on a bent limb |
| Rig Creator | 101 posed claims per human file; 25 primaries | 6 of 101 on `biped_light`, 2 of 17 on `leg_single`; 0 of 25 primaries (the tester had run probe scans before writing, so this is not independent) |
| Mixamo | 28 primary claims per file | 0 of 28 on the bipeds; 2 of 28 primary claims plus 2 partial entries on each of the two body files. The reviewer shows the overturned foot IK entry fails on the bipeds too: the biped drafts passed only because the check accepts one passing axis |

- **The truth conventions were not uniform.** Rigify's tester used the reversed reading (pivot at the bone's tail) for the quadruped's rear trunk and the forward reading for the human lower spine, although it is the same mechanism. Under one convention the dog changes by one joint and the human score does not change.
- **Reviewer against tester tables.** The reviewers' own tables agreed with the testers' on 20 of 22 primaries (Rigify), all 21 (Auto-Rig Pro), 21 of 22 (CloudRig), and 20 of 22 (Rig Creator: the same bone and FK primary on every joint except the two clavicles, which differ only in which bone is taken as the joint). Mixamo had 0 disagreements on 28 primary claims as first written. The Mixamo reviewer's own sweep passed an axis only if it passed at 0.1, 0.2 and 0.4 rad in both signs and in four switch states, stricter than the shared check.
- **The pole check fails on straight limbs.** CloudRig's chain is flattened, so the frozen pole check failed 4 of 4 claims at rest and passed 4 of 4 on a bent limb. The dog IK-target check on Auto-Rig Pro used the wrong chain root for its three-bone legs.
- **A table from one reader is incomplete, but scans need the same scrutiny.** Rig Creator: posing every pose bone against every joint added 82 to 95 controls per human file that pass the shared check (10 to 14 as valid, the rest twist-only). The reviewer flags most of the additions (121 of 249 claims in the extended table, mostly whole-body and twist-only entries that fail an anatomical upstream test), and the added clavicle entries are spine controls. So the count shows what the check accepts, not the number of missing valid controls.

## 7. Engine facts for the rig description

Corrected by the reviews. Bone names are for the left side unless stated.

| Item | Rigify | Auto-Rig Pro | CloudRig | Rig Creator | Mixamo |
|---|---|---|---|---|---|
| IK/FK switch: where, values, default | property `IK_FK` on `upper_arm_parent.L/R` and `thigh_parent.L/R` (quadruped front legs `front_thigh_parent.L/R`). 0 = IK, 1 = FK. Default 0 (IK) | property `ik_fk_switch` on the IK target (`c_hand_ik.l`, `c_foot_ik.l`). 0 = IK, 1 = FK. Default 0 on humans; the bird's wings default to 1 (FK). Values between blend | float properties on one hidden bone `Properties`: `ik_left_arm`, `ik_right_arm`, `ik_left_leg`, `ik_right_leg`, `Spine_ik`. 1 = IK, default 1. Values between 0 and 1 blend | four floats on the armature object: `rig["RGC_Armature_GrupsProps"][0]["arm_ik_fk_L"]` and `arm_ik_fk_R`, `leg_ik_fk_L`, `leg_ik_fk_R`. 0 = FK, 1 = IK, default 1. Fingers and tongue have their own. Generator chains have none | float property `ik_fk_switch` (0.0 to 1.0) on the IK control (`Ctrl_Hand_IK_<S>`, `Ctrl_Foot_IK_<S>`; the legs' actual IK target is the hidden `Foot_IK_target_<S>`). 0 = IK, 1 = FK. Default 0. One per limb |
| Works with scripts off | yes: drivers are `SUM` or simple `var == N` expressions (89 on the biped) | yes: all 194 drivers of the light biped are simple expressions | yes: all 264 drivers valid, none needs Python | the drivers are simple, but see the next row | yes: 100 drivers, `var` and `1-var` |
| Works with the add-on absent | yes; the UI script is not run | yes; the add-on's snap operators were not checked | yes; the `cloudrig.py` text block is not needed | only in the stored FK state. With the group missing, all 250 drivers are invalid. A stand-in group or rewritten driver paths give 229 valid | yes |
| Stretch: default, how turned off | on by default (`IK_Stretch` 1.0); set 0 on the `*_parent` bone. FK limbs do not stretch | off by default (`auto_stretch` 0; bird wings 1.0). `stretch_length` scales the chain | off by default (`ik_stretch_<side>_<limb>` 0); raise the property to turn it on | on by default (`use_stretch` driven by `arm_stretch_to_*`, `leg_stretch_to_*`, default 1); set 0 to turn off. Stored in the file: off. Chains: on, cannot be turned off except by editing the constraint | none (`use_stretch` False). Limbs do not stretch |
| Pole: default and mechanism | off by default. `pole_vector` (default False) un-mutes the constraint `IK.001` that carries the pole target and un-hides the pole control. While off, the pole control is hidden and dead, and the Y rotation of `thigh_ik.*` / `upper_arm_ik.*` aims the knee or elbow (shin and forearm turn 1.0 per radian) | always on. `pole_parent` (default 1) chooses whether it follows the foot or hand. Pole angle driven by the Y rotation of `c_arm_ik` / `c_thigh_ik` | always on. No on/off switch. `ik_pole_follow_<side>_<limb>` (default 0 = follows `root`, 1 = follows the IK target). Flattened chain: little effect on a straight limb | property default on (`arm_rot_*`, `leg_rot_*`); stored in the constraints: off. Arm properties are named for the other side (`arm_rot_R` drives the left arm). Chains: always on | always on in IK. Leg poles hang on the foot IK control (turning the foot swings the knee); arm poles on `Ctrl_Hips` |
| Spine control model | shared and reversed. `torso` and `spine_fk` both turn the pelvis on all three axes; `hips` turns it on twist only; `chest` turns two segments by 0.5 each. The lower FK chain is reversed (`spine_fk` and `spine_fk.001` turn `DEF-spine` and `DEF-spine.001` about their upper ends); `spine_fk.002` and `.003` are forward. Quadruped tail chain stacks copy-rotation: gains 4, 3, 2, 1 at the tip (tester's reading, not re-checked by the reviewer) | one control per joint, gain 1: `c_root.x`, `c_spine_01.x`, `c_spine_02.x`, `c_neck.x`, `c_head.x`. Each spine and neck control carries everything above it; `c_root.x` turns the pelvis and legs only (the spine hangs on `c_root_master.x`). Humans have two spine bones | shared with gains: `HIP-Spine`, `CHST-Spine`, `FK-Spine` each turn `DEF-Spine` by 0.5; `FK-Chest` turns `DEF-Chest` by 0.5. The middle spine bone has no own control. Which set is live depends on `Spine_ik` | shared with gain 1.5: `hips` (pivot 0.094 of the height), `shoulders`. 1:1 controls: `rot_spine_DOWN.002`, `rot_spine_UP.001`, `rot_spine_UP.002`, `neck`, `head`. `def_spine.002` has no own control. Chains: one FK control per bone | one control per joint, 1:1, as a parented chain from `Ctrl_Master` down to `Ctrl_Head` |
| Root and body controls | `root` is the world root. `torso` is the body control (`torso_parent` switches its parent between none and the root) | `c_pos` and `c_traj` are world roots (both move the IK targets too). `c_root_master.x` is the body control. `c_root.x` turns the pelvis and the legs, not the spine | `root` is the world root. `TORSO-Spine` is the body control | `Root_move` is the master. `Root_hip` is the centre-of-gravity control: in the add-on's IK state it moves the hands but leaves the IK feet. `root_rotation` rotates about the hips. Chains: no master root | `Ctrl_Master` is the world root. `Ctrl_Hips` is the body control (in IK the IK hands and feet stay) |
| Parent and follow switches | `IK_parent`, `pole_parent`, `FK_limb_follow`, `torso_parent`, `neck_follow`, `head_follow`, `tail_follow` | `head_free` (1 = the head follows the neck, 0 = it follows `c_traj`), `pole_parent`, pins `elbow_pin` and `leg_pin`, `arm_twist`, `thigh_twist`, `fix_roll`, `fingers_grasp`, `bend_all` | `ik_parents_<side>_<limb>` (integer 0 to 3), `fk_hinge_<neck, head, side_arm, side_leg>`, `ik_pole_follow_*`. All act on Armature-constraint target weights | `arm_followed_*` (0 to 4), `leg_followed_*` (0 to 2), finger and pole follow switches. Stored property value for the arms: 1 (`Root_hip`); stored constraint weights: `Root_move`; add-on default: 4 (`ROOT_ARM`) | none. `ik_fk_switch` is the only custom property |
| How deform bones are parented | the spine DEF bones are chained; limbs hang on `ORG-` bones; the quadruped's tail and rear trunk are parented from the tip toward the body (reversed) | flat: parented to `c_traj` or helper bones and following the IK chain by constraints (Copy Rotation, Stretch To). Dog legs are three-bone IK with chain root `c_thigh_b` | each limb segment is two DEF bones, each a Stretch To child of a hidden `STR-` bone. The deform tree is cut there: `DEF-UpperArm_1`, `DEF-Thigh_1`, `DEF-Neck` and `DEF-Shoulder` have no deform parent | 188 deform bones parented to non-deform `cont_*` bones with no parent. The real hierarchy comes from Copy Transforms and Stretch To constraints. Arm, forearm, hand, shin and clavicle have no deform ancestor | every deform bone except the two toe-end bones copies a control or helper by constraint. Posing a deform bone moves nothing for 23 of 25 on `biped_light`. Parenting is not described in the sources |

Further facts the description needs:

- **Rigify:** `upper_arm_fk.L` turns a deform bone only when `IK_FK` = 1. In the shipped IK state it turns none. With `IK_Stretch` 1 the limb follows the IK target without limit (pull 30 % of limb length gives length 1.30). With 0 it stops at full extension (1.036).
- **Auto-Rig Pro:** `c_thigh_b.*` is a second FK control of the thigh. The deform bones copy the IK/FK result by constraint, so the shipped IK state makes the FK controls inert until `ik_fk_switch` is 1.
- **CloudRig:** for `fk_hinge_*`, 1 means rotation is not inherited from the parent. Limb segments use 15 B-Bone segments with scale and ease drivers. The measurer reads bone matrices and does not see B-Bone curves.
- **Rig Creator:** there are two readings of the clavicle: `def_shoulder_*.001`, the chest-to-clavicle connector, and `.002`, which `shoulder_*` turns 1:1. `ik_arm_*.001` and `ik_leg_*.001` (visible, shaped, Y rotation only) move nothing while the pole is on. Some controls work only in one state: `rot_subspine` turns the neck 1:1 in the stored state but not with the group's `head = 1`. The FK foot control also turns the lower shin segment (0.16 to 0.47), and hand twist goes 0.4 into the forearm.
- **Mixamo:** no gains other than 1. The clavicle control `Ctrl_Shoulder_<S>` does not carry the FK arm. The FK arm hangs on `Ctrl_Spine2` and only copies the shoulder's location.

**What the description has to be able to say.** These follow from the table.

1. **The switch state a control is valid in.** FK controls do nothing in the shipped IK state on Rigify, Auto-Rig Pro, CloudRig and Mixamo, and on Rig Creator in the add-on's state, and IK controls do nothing in FK. An entry must carry the smallest set of switch values under which it holds, not "everything flipped".
2. **Switch values, polarity and default per engine.** 0 means IK on Rigify, Auto-Rig Pro and Mixamo, and FK on Rig Creator. The default differs. Some switches are float blends.
3. **Poles that are off by default.** On Rigify the pole control is hidden and dead until `pole_vector` is on, and the knee or elbow aim is carried by another control (`thigh_ik` Y) while it is off. A pole entry needs its precondition, and the aim control needs its own entry.
4. **Chains that must not stretch while being fitted.** Rigify ships with IK stretch on, and so do Auto-Rig Pro's bird wings (`auto_stretch` 1.0) and Rig Creator in its add-on state (its stored constraints have stretch off; its chain rigs always stretch). A write-back that places an IK target must keep it within reach or set the stretch property to 0, or the limb is silently lengthened.
5. **Shared controls with gains.** CloudRig 0.5, Rig Creator 1.5 and 0.5, Rigify 0.5, and Rigify's stacked tail chain (4, 3, 2, 1, tester only). A joint can have no own control, or be driven by two controls together.
6. **A body control distinct from the world root.** `torso` against `root`, `c_root_master.x` against `c_traj`, `Root_hip` against `Root_move`, `Ctrl_Hips` against `Ctrl_Master`, `TORSO-Spine` against `root`. Both are needed. The right one depends on whether IK targets follow it.
7. **Where switches are stored.** An object-level property group (Rig Creator), a hidden `Properties` bone (CloudRig), pose-bone properties on a limb bone (Rigify, Auto-Rig Pro, Mixamo). The description must say where. Only Rig Creator stores them outside bones.
8. **A rig whose switches only exist while an add-on is registered.** Without the add-on Rig Creator's drivers are invalid and the file holds one state. The description must state which state the file holds and whether the properties are reachable without the add-on.
9. **Switches that act on constraint weights or mutes, not influence.** Pole on/off (mute), parent and follow (target weights, `SWITCH_PARENT`), hinge, integer parent choices.
10. **Left/right mapping by what a property drives, not by its name.** Rig Creator's arm pole and stretch properties are named for the other side.
11. **Reversed chains.** A tail whose control chain points away from the body and whose deform bones are parented tip to base, with a pivot at the bone's tail.
12. **Hidden and helper bones that tie with the real control,** and which collection the animator sees. On Rigify two spine primaries (`spine_fk.002`, `.003`) sit in the visible Tweak collection, not in the main `Torso` collection.

## 8. The Rig Creator case

Rig Creator's human template shows a different failure from the other engines. The file stores two states that disagree, and the measured state is very likely not the one an animator gets: with the add-on registered, the stored property values would set IK. This was reproduced with a stand-in group; the add-on itself was not run.

**Stored state against the add-on's state.**

- From the file: the IK copy constraint (`Copy Transforms.001`) on the arm and leg bones has influence 0.0, the pole `IK.001` has influence 0.0, `use_stretch` is False, and the arm targets' Armature constraint weights sit on `Root_move`. That is FK, pole off, stretch off.
- The property group stored in the same file holds `arm_ik_fk_L/R = 1.0`, `leg_ik_fk_L/R = 1.0`, `arm_rot_* = 1`, `leg_rot_* = 1`, `*_stretch_to_* = 1`, `arm_followed_* = 1` (`ROOT_HIP`), `leg_followed_* = 0` (`ROOT_MOVE`) and `*_pole_followed_* = 1`. That is IK, pole on, stretch on, arm follow `Root_hip`.
- The add-on's defaults are IK, pole on, stretch on. The add-on's source (read for property names, defaults and UI labels; not run) has no load handler that sets the rig. Why the two states differ in the saved file was not checked.
- With a stand-in group registered, Blender's own evaluation changes 99 driven values from the stored ones. All IK copies go from 0 to 1, poles and stretch go on, the arm targets move to `Root_hip`, the pole follow goes on, and 12 mouth-corner constraint values change. The rest pose differs by at most 0.44 mm between the two states.

**What works without the add-on.**

- FK works as stored. The measurer (scripts off, add-on absent) sees only that state. It lists 0 switch candidates (its switch finder does not accept a property inside a property group), 0 of 4 IK targets and 0 of 4 poles.
- IK works when a property group of the same name is registered (no add-on code is needed), or when the 250 driver paths are rewritten in memory from `RGC_Armature_GrupsProps[0].x` to `["RGC_Armature_GrupsProps"][0]["x"]`. Measured: 229 drivers valid in both cases, and the IK/FK value switches the constraint. The tester reports that Blender's own evaluation matches the tester's emulator for IK/FK, stretch and pole toggles on `biped_light` (the only file compared). The follow drivers are simple (`arm_followed_L == 1`) and evaluate with scripts off.
- Unchanged measurer in the IK state: poles 4 of 4 (found through the forearm and shin twist pairs; the hidden `ROOT_POLE*_2` bones are also reported), IK targets still 0 of 4, switches 0 of 4. The tester's strict 4 of 22 in that state was scored against FK. Against the IK route it is 12.

**Hand corrections in each state (light biped).**

| Case | Joints to correct | Which |
|---|---|---|
| Stored file, FK (what was measured), reviewer's table | 2 required (and 6 more land on a valid control that is not the FK chain's) | `hips` (`Root_hip` turns the whole body), `spine1` (`Root_move`). Optional: `root_arm_*`, `root_leg_*`, `rot_feet_*` instead of the FK chain controls |
| Same, the clavicle read as `.001` | 4 | the above plus `clav_L/R` (`rot_spine_UP.002` is the chest control) |
| Add-on state (IK), reproduced with a stand-in group, proposal taken from the stored run | 14 joints, plus 4 IK targets, 4 poles, 4 switches missing | `hips`, `spine1`, and on both sides `uarm`, `farm`, `hand`, `thigh`, `shin`, `foot` (FK controls that do nothing in IK) |
| Add-on state, measurer run in that state (stand-in group) | 10 joints, plus 4 IK targets missing | `hips`, `spine1`, `uarm_*` (twist helper `cont_arm_UP_*.001`), `farm_*` (hidden target parent `ik_arm_*.003.001`), `thigh_*` (`root_rotation`, the whole body), `shin_*` (hidden target parent `ik_leg_*.005`) |

In the add-on's IK state the strict score of the stored-run proposal is 8 of 22. Counting FK controls that do nothing in IK, any route would be 20. If the add-on behaves as its stored values and drivers say (not checked with the add-on itself), the 14 or 10 of the add-on state is what an animator would correct, not the 2 of the stored file.

**Other Rig Creator facts for the description.** Arm properties are named for the other side. `arm_rot_R` and `arm_stretch_to_R` drive the left arm, and the add-on's panel labels them so that a user sees the toggle on the side it acts on. `ik_arm_*.001` and `ik_leg_*.001` are visible, shaped and dead while the pole is on. With the pole off, `ik_arm_R.001` Y swings the arm (forearm 1.0, upper arm 0.5). The hips control has gain 1.5 and pivots at the waist. The generator chains have no switch and no custom property; 0 drivers were counted on the dog and leg files.

## 9. What it means for the plan

1. **The pass mark of the first test is not met.** On joints alone one light-biped rig of five passes (Auto-Rig Pro); counting IK targets, poles and the body control, none does. Joints to correct on the light biped: 2 on Rigify (1 if `torso` is accepted), 0 on Auto-Rig Pro (but 5 other corrections), 7 on CloudRig, 2 on Rig Creator as stored and 10 to 14 in the add-on's state, 4 on Mixamo.
2. **The joint score flatters the result.** Most corrections are outside the joints: IK targets, poles, switches, the body control, false IK targets and poles, and the switch state. Auto-Rig Pro scores best on joints and needs 5 corrections, plus the over-flipped switch state of 12 joints. CloudRig needs 13 on joints and limbs plus about 65 deletions and additions. The pass mark should count what a user has to fix, not joints matched against a table.
3. **The misses traced so far point to a small number of rules, each with a proposed fix** (section 5), so a second version of the measurer is worth building. It must be tested on rigs none of the fixes were tuned on. The fixes tried here were chosen on these files, several were not run at all, and some are mixed or harmful elsewhere (three shown to hurt: dropping the opposite-sense test, the parent-stays-still rule on reversed chains, the whole-body rule (B); the one-axis rule (A), the twist-only rule and the geometric chain fix also lose answers on other files).
4. **A description written once per template is likely to carry to other human characters built from it.** Within each engine the joint score was the same on four to seven human bodies (CloudRig's male body 3 lower), but some answers moved with 1 to 2 cm of rest-pose change (Rigify hips and `spine1`, Rig Creator `spine1`), and the body was not varied for animals (section 4). So one rig per engine template gives most of the facts for human characters from that template, to be confirmed per character where a threshold meets the rest pose. This favours a description, or a template-keyed entry (the "kit" kind of entry in #7167) written once per generator, over measuring each rig.
5. **A short guided setup remains necessary.** The measurer cannot settle which valid control the animator uses (hips, chest, which of two clavicle readings). It cannot see switches kept in a property group, or switches that exist only while an add-on is registered. It leaves 0 to 7 joint corrections on the light biped as stored (10 on the CloudRig male body, 10 to 14 on Rig Creator in its add-on state) plus the limb corrections. The setup should start from the measured qualifying list (the truth control is on it for 19 to 22 of 22 light-biped joints as stored; 15 of 22 on Rig Creator measured in its add-on state) and show the state each entry holds in.
6. **The description must be able to say what section 7 lists.**
7. **Cost is not the obstacle.** The slowest file took 138 s (CloudRig head, 901 bones; measured with other programs running, a repeat of one file took 18.2 s against 12.2 s), and a Rig Creator human file 26 to 60 s. A one-time analysis step whose result is saved fits that.

## 10. Not checked

- Files not run: 8 per engine for Rigify, Auto-Rig Pro and CloudRig (`body_female_realistic`, `body_male_stylized`, `biped_tail`, `quad_horse`, `wing_dragon`, `leg_pair`, `foot_realistic`, `head_animation_realistic`) and 2 for Mixamo (`body_female_realistic`, `body_male_stylized`). Rig Creator ran all 18.
- Reviewer independence per file. A reviewer's own truth table exists for the light biped of every engine, the Rigify dog and all five Mixamo files. A second person re-posed, at other steps and switch states, the light biped of every engine, all four CloudRig human bodies, the CloudRig `leg_single` and all five Mixamo files, and re-posed the FK primaries of the Rig Creator `quad_dog` and `wing_dragon` (0.1, 0.3 and 0.4 rad). Every other file was rescored only or rests on the tester's table, as marked in 3.3.
- The real add-ons. Auto-Rig Pro, Rig Creator and the Mixamo add-on were not installed or run. Their own operators (snapping, UI, load behaviour) are unchecked. Why the Rig Creator file stores two contradictory states is unchecked. Rig Creator's stretch swap and follow switches were read from drivers and the UI source, not posed. The IK state of the other six Rig Creator human bodies was not run. The Rig Creator add-on's source was read (property names, defaults, panel labels) but not run. Not checked: whether drivers rewritten to raw paths still work with the add-on installed; the IK stretch factor; the generator's IK/FK snapping warnings.
- Mesh-level deformation: B-Bone effects, twist, and whether automatic weights change any answer (the weights are not cleaned).
- Face controls (the Auto-Rig Pro jaw opening is a translation, and eyes are aimed by targets). Fingers beyond Rigify's 30 per human and the hand files. Toe-end and head-top bones. The Mixamo foot-roll cursor and toe-roll mechanism. The Rigify face rig on the three body files (eyes, lips) was not scored; the jaw's two valid answers and the toe answered by its IK control were not re-tested by the reviewer.
- Pole controls on the Rigify dog, bird and digitigrade leg at other step sizes. Rigify pole and stretch beyond the human biped. Auto-Rig Pro poles posed at 0.05 m only (0.01 m for the hand and dog). The Auto-Rig Pro dog's front legs are non-linear at rest (a 0.01 m step moves the thigh head 5.2 times the step), so nudge answers there may depend on the step. The `valid` and `partial` lists of the non-human Auto-Rig Pro tables have the same unchecked ancestor weakness as the human ones.
- Proposals on rigs none of them were tuned on. A two-sided nudge inside the measurer. The mirror fix on engines other than Mixamo. The geometric chain fix on Rig Creator. Whether the visible-collection filter loses controls in files saved with hidden collections. Whether the arm-end bend threshold holds at nudge sizes other than 0.01 of the height.
- Leave-one-engine-out numbers for the proposals, as the run plan asked. The cross-engine figures in section 5 apply a fix built on one engine to the light biped of the others, scored against the testers' tables before the reviews' corrections; no fix was run on a rig it had not been looked at on.
- Interactive behaviour: undo, the modified flag of the file, measuring in Edit or Pose Mode.
- Timing without other jobs on the machine (CloudRig seconds were measured with other programs running).
- Rigs with complex Python drivers. None were found where drivers were listed (for Auto-Rig Pro, the light biped only).

## 11. Files

In this folder:

- `FINDINGS_ROUND2.md` (this file), `SOURCES.md` (source file and section for each figure), `EDITS.md` (every edit made to a copied file).
- `PREP_REPORT.md`, `TRUTH_GUIDE.md`, `RUN_PLAN.md`: the preparation on three Rigify files, how truth tables are written and checked, and the run plan.
- `code/`: wrapper, scorer and posing-check scripts.
  - `code/frozen/` holds the five frozen files of the first test. `measure_frozen.py` (the measurer) is byte-identical to the first test's file and matches its hash in `SHA256.txt`.
  - The other four differ from the first test's files only in folder-path constants, replaced by placeholders for publication: `LIB` and `W` in `rigload.py` (lines 4 and 5), `R` in `run_measure.py` (line 20) and `score.py` (line 6), `T` in `truth.py` (line 4). Their hashes therefore no longer match `SHA256.txt` (the first test's hashes, which the files used in the runs matched before and after every run); `SHA256_published.txt` holds the hashes of the published copies. `rigload.py` and `run_measure.py` were not used by the runs (the wrapper replaces them). `rigload.py` and `truth.py` still name the first test's rigs and library files (see `EDITS.md`).
- `truth/`: the preparation tables for the Rigify light biped (verified, and the earlier convention) and the Rigify single leg.
- `results/`: preparation scores and summaries for three Rigify files, and the cost estimate.
- `engines/<engine>/` for `rigify`, `arp`, `cloudrig`, `rigcreator`, `mixamo`:
  - `ENGINE_REPORT.md`: the tester's report.
  - `truth/`: the final verified truth tables, no drafts. Rig Creator has two versions per file: `rigcreator__<id>.json` (v1, verified) and `__v2.json` (v1 plus an exhaustive posing scan). CloudRig has `cloudrig__biped_light__posthoc.json` (hidden `ROOT-` bones added as valid after the run; the reviewer's independent table gives the same 19).
  - `results/`: score tables (`scoreM_*.json`), what the measurer printed per file (`summary_*.txt`), and the engine's table file.
  - `review/REVIEW.md`: the reviewer's report, with `review/truth/` (the reviewer's own tables; for Rigify `review/truth_review_*.json`) and the small reviewer score and check files in `review/out/` and `review/results/`.
- Not published: measurer response arrays, run logs, rig dumps, and the testers' and reviewers' own scripts (the reports name them). The 79 rig files and the unrigged meshes belong to the controlled file, not to this record.

## 12. Credits

Rig engines used (versions that built the rigs in the controlled file; Auto-Rig Pro, Rig Creator and the Mixamo add-on were not run in this test):

- Rigify.
- Auto-Rig Pro 3.72.37 (a paid add-on).
- CloudRig 2.2.34.
- Rig Creator 1.5.3 (a paid add-on).
- The Mixamo add-on 1.2.3, control rig, on locally built skeletons that use Mixamo's bone names.

No add-on code is part of this record. The sources do not state the licences of the engines. Check each engine's own licence text before relying on this record for more than citing results.

Human bodies: the Blender Studio human base meshes, used for the four human body subjects. Their licence is as stated in the base-mesh bundle's own licence text, to be confirmed before any redistribution; the notes that come with the controlled file do not state it. The other subjects use base meshes built for the controlled file, with no third-party geometry; their licence is still to be confirmed.
