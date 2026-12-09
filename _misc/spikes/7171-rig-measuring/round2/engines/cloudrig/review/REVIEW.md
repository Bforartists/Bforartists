# Review: the frozen measurer on CloudRig 2.2.34

Independent review of `engines\cloudrig\` (ENGINE_REPORT.md, truth\, results\, code\). Build `5.4.0 Alpha daac4b00d943`, headless,
`--factory-startup`, script auto-execution off. Everything below was rerun with my own scripts in `review\code\`. The frozen files are
unchanged (all five sha256 equal to `SHA256.txt`, in the shared folder and in the tester's copy). I imported only byte-identical copies
(`review\code\frozen_copy\`, same sha256) so that no cache file was written next to the tester's frozen code.

## Verdict

**Numbers that hold**
- Strict scores 15, 15, 12, 15 of 22 on `biped_light`, `biped_heavy`, `body_male_realistic`, `body_female_stylized`. My own, independently
  written table gives the same strict numbers. Repeat runs are bit-identical; rig unchanged; right armature; no dependency cycles.
- 19 of 22 on `biped_light` when posing-valid controls count. This is **not only post hoc**: my table, written before I looked at any score,
  lists the hidden `ROOT-UpperArm`/`ROOT-Thigh` bones as valid because they pass posing, and gives 19 (heavy 19, female 19, male 16 to 17).
- Spine: no own control for `spine1` and `spine2` (gains 0.5). Confirmed by posing every one of the 242 bones in 4 switch states.
- IK/FK switches 5 of 5; poles 0 of 4; arm IK ends missed on light and heavy; all switches work with scripts off.

**Numbers or explanations that change**
- **The arm IK-end miss is not explained by the rest bend alone.** The measurer translates each channel in the + direction only. On
  `biped_light`/`biped_heavy` the local Y axis of `IK-Hand` points exactly along the arm, away from the shoulder: +Y is a pull, which the
  no-stretch `Limit Distance` blocks on a near-straight arm (hand moves 4 % of the step), and X and Z swing the arm as a whole (both bones turn
  the same way, which the IK rule rejects). Varying the bend in memory on `biped_light`: rest bend 6.3 and 10.9 degrees missed, 15.5 / 20.1 /
  29.3 / 40.6 found; pose bend 13.1 degrees and more found. **But at 6.3 degrees the end is found when `IK-Hand` is turned 30 or 45 degrees in
  rest** (axes then have a push component toward the shoulder), and `hand_realistic` is found at **8.0 degrees** for the same reason. The
  female (11.2 degrees) is found on all three axes through push components of 0.33 and 0.25, not through her bend. Cause: one-sided nudge plus
  axis alignment plus no stretch; the bend matters only for the pull axis (threshold between 10.9 and 13.1 degrees on this arm).
- **The leg explanation is wrong.** Legs are not found "by rotating `IK-Foot`": the IK rule uses translations only. `IK-Foot`'s local +Z is
  world up, i.e. toward the hip: a push that bends the knee. That is why legs are found at 5.5 degrees.
- **Poles: the cause holds, with a second mechanism.** A pole step (1.8 cm) turns the IK chain by 0.0345 rad, mostly as twist about the
  shoulder-hand line; CloudRig's `Transformation (Counter-Rotate)` (influence 0.9 on `STR-UpperArm_1`, `STR-Thigh_1`) removes 90 % of that
  twist from the deform bones, so they turn 0.004 rad, under the measurer's fixed 0.02 rad. The remaining swing grows with the bend: 0.0085
  (24 degrees), 0.012 (37), 0.017 (52), 0.023 (74, found). Poles need an elbow bend near 60 to 74 degrees for the measurer, not "a bent limb".
- **The male foot miss** is two gates missed by small margins, caused by twist loss in a Stretch-To deform bone: `DEF-Foot` keeps its twist
  from `DEF-Knee_2`, so a `FK-Foot` rotation reaches it only as the part perpendicular to the foot. The male foot is toed out 30.2 degrees
  (light 0.0, female 18.0); `FK-Foot` axes are world-aligned in every body. X-axis ratio = axis agreement = sin(angle) = 0.886 (gate 0.9).
  The only passing axis (Z, 0.922) leaves the toe turning differently from the foot by 0.259 of the step (rigid tolerance 0.25), so
  `FK-Foot` is classed "does not carry its children" and drops below rank 12. The tester's "axis gate 0.886 against 0.9" is confirmed; the
  rest is now isolated.
- **The male hand miss** (`hand_L` only, `hand_R` is right) is a tie: `FK-Hand.L` and `IK-M-Hand.L` have equal keys down to the count of
  all pose bones moved (116 against 115). On `biped_heavy` the same count goes the other way (114 against 115). Not a body property.
- **"Scripted-weight switches" contradiction resolved.** Hinge, IK parent and pole follow are drivers of type SCRIPTED with simple
  expressions (`1-abs(parent-0)`), which Blender evaluates without Python; all 264 drivers are valid and none needs Python. Posed headless
  with auto-execution off, every one works (numbers in section 3). The measurer misses them because its switch finder only follows drivers
  whose target path ends in `.influence`, `.mute` or `.enabled`; these drive `Armature` constraint `targets[i].weight`. Nothing to do with
  scripts. 14 such properties exist on `biped_light` (6 hinge including neck and head, 4 parents, 4 pole follow); the tester's "11 of 16"
  should read 12 of the 16 listed, plus 2 hinge properties not in the table.
- **The proposed filters were run (offline re-analysis of the saved responses).** A visible-collection filter adds 4 strict on every human
  (15 to 19, male 12 to 16). A deform-bone filter adds nothing: the measurer then names `P-STR-Hips` (hidden) for hips, spine1 and spine2;
  with both filters it names `HIP-Spine` for all three, still wrong. Tuned on these files.
- **Hips truth: two valid answers.** The tester never tried `HipsLower-Spine`. It passes on two axes (pivot 7.3 % of height, gate 8 %)
  on light, heavy and female and does not move the upper body, so TRUTH_GUIDE rule 2 makes it primary there. On the male its pivot is 9.5 %
  and it fails, so the rule gives `TORSO-Spine` there. The scores do not change (the measurer answers `DEF-Hips` everywhere).

**Unproven**: the non-human tables (dog, bird, hand, head) were not rewritten independently; only `leg_single` was re-posed (holds).

## 1. Corrected score table (frozen measurer output unchanged, scored with my table, frozen scoring helpers)

| file | tester strict | reviewer strict | valid | any route | truth ctrl in top 12 | 22 minus any route | joints an animator must fix |
|---|---|---|---|---|---|---|---|
| biped_light | 15 | 15 | 19 | 19 | 20 | 3 | 7 |
| biped_heavy | 15 | 15 | 19 | 19 | 20 | 3 | 7 |
| body_male_realistic | 12 | 12 | 16 | 17 | 16 (17 with `TORSO-Spine` for hips, the rule's answer on this body) | 5 | 10 |
| body_female_stylized | 15 | 15 | 19 | 19 | 20 | 3 | 7 |

Same 22 joints and bone mapping as the tester (`DEF-UpperArm_1`, `DEF-Knee_1` etc.; `spine3` shares `DEF-Chest` with `spine2` and counts as
right when the measurer says none, so one of the 22 is trivial). Body control `TORSO-Spine`: right on all four. With a visible-collection
filter (proposal, tuned here): strict 19, 19, 16, 19.

"Joints an animator must fix" counts measured answers that are a deform bone, a hidden mechanism bone, or not a valid control. "22 minus any
route" (RUN_PLAN definition) treats hidden valid bones as right; an animator cannot select them (their collections are hidden), so the
right-hand column is the one for the pass mark. **Pass mark (no hand correction): 0 of 4 CloudRig humans.**

## 2. Findings by importance

### 2.1 Truth table: written independently, compared entry by entry
My table (`review\truth\rv_cloudrig__biped_light.json`, made by `code\make_rv_truth.py`) was written from my own dump (`out\dump_biped_light.json`)
and posing of every rotatable bone (`code\rv_pose.py`: steps 0.1 and 0.4 rad, both signs, 4 states: IK default; FK (`ik_*` 0, `Spine_ik` 0);
IK with hinge 1, parents 1 or 2, pole follow 1; FK with the same). Check rule: one axis where every step and sign gives ratio 0.8 to 1.25,
head within 8 % of height of the axis, every anatomical deform ancestor under 0.1 (I use anatomical ancestors because CloudRig's deform tree
is cut at the `STR-` bones: `DEF-UpperArm_1`, `DEF-Thigh_1`, `DEF-Neck`, `DEF-Shoulder` have no deform parent).
- Draft: 105 claims; posing overturned 3 (`ROOT-Neck` and `ROOT-Head` valid only with hinge 0, moved to partial; `FK-Chest` for the neck
  passes on twist in FK, moved from reject to partial). Final: 102 claims, 0 failures on light, heavy and female; on the male 4 failures
  (hips primary `HipsLower-Spine`, and `Hips` as a valid thigh control with hinge on).
- The tester's 36 claims all pass my re-posing on all four bodies (other steps, other switch states).
- Entry by entry: **21 of 22 primaries agree.** The one difference is the hips (above). The tester's table has no `valid` lists and few
  `reject` entries; mine adds the hidden valid bones (`ROOT-UpperArm`, `FK-HNG-UpperArm`, `ROOT-Thigh`, `FK-HNG-Thigh`, original `Hips`,
  `FK-HNG-Neck/Head`, `IK-M-Hand`, `P-IK-Hand`, `IK-M-Foot`, `P-IK-Foot`, `IK-M-Toes`). For `spine1`/`spine2` I searched all 242 bones:
  the only bone that passes is the deform bone itself, on twist. Null is right.
- "Not independent" (9 tables from one template): for the humans this matters little, the template passes my re-posing on heavy and female
  with 0 failures; on the male only my extra hips claim fails. Strict reading of the spine against the design reading (`FK-Spine`,
  `FK-Chest`, `CHST-Spine` with gain 0.5): **no score changes either way** (the measurer's band 0.8 to 1.25 rejects a 0.5 control and it answers
  the deform bone).

### 2.2 Causes of misses, tested one by one

| tester's cause | test | result |
|---|---|---|
| hips/spine1/spine2: deform bone chosen, no deform filter | re-analysed saved responses without deform bones | **Partly refuted.** Deform bones are chosen (they keep twist under `Stretch To`, pass on Y alone, pivot 0). Removing them does not help: `P-STR-Hips`, then `HIP-Spine` (visible filter too). Real cause: the measurer ranks a pivot within 1 % of height before channel count, and has no "nothing upstream" test. `TORSO-Spine` pivots 65 mm from the hips head, `HipsLower-Spine` 130 mm. |
| uarm/thigh: hidden `ROOT-` bones, no visibility test | ranking keys; visible filter | **Confirmed, mechanism added.** `ROOT-UpperArm` passes on 3 channels, `FK-UpperArm` on 2 because CloudRig cuts its twist at the shoulder to 0.10 (counter-rotate 0.9); the key ranks more channels first. Visible filter fixes all four. |
| male hands: hidden `IK-M-Hand` | ranking keys male vs heavy | **Refined:** a tie decided by the count of moved pose bones (116 vs 115); only `hand_L` misses. |
| male feet: axis gate 0.886 vs 0.9 | posing on 4 bodies, foot angles | **Confirmed and isolated**: toe-out 30.2 degrees; twist loss in `DEF-Foot`; second gate (rigid 0.259 vs 0.25). |
| arm IK end: rest bend 6.3 degrees | bend varied in memory (rest edit 0.02 to 0.15 of chain length, pose 0.005 to 0.2), `IK-Hand` axes turned 30/45 degrees | **Partly confirmed.** Bend threshold 10.9 to 13.1 degrees for the pull axis; with turned axes found at 6.3; `hand_realistic` found at 8.0. |
| poles: straight limbs | same runs | **Confirmed, needs about 60 to 74 degrees**; twist removed by counter-rotate; fixed 0.02 rad threshold. |
| legs found by rotation | raw responses | **Refuted**: found by translating `IK-Foot` up (+Z, toward hip). |
| body control on parts without torso | not rerun | not tested here (same as Rigify per prep report). |

Bend sweep (`out\ikb\`, frozen measurer on `IK-Hand`, `IK-Foot`, `POLE-*` only):

| change in memory | elbow bend (deg) | arm IK end | arm pole | pull-axis hand ratio |
|---|---|---|---|---|
| none | 6.3 | no | no | 0.044 |
| rest +0.02 | 10.9 | no | no | 0.128 |
| pose 0.005 | 13.1 | yes | no | 0.184 (end found on `DEF-Forearm_2`) |
| rest +0.04 | 15.5 | yes | no | 0.259 |
| pose 0.02 | 23.9 | yes | no | 0.609 |
| pose 0.1 | 52.3 | yes | no | 1.0 |
| pose 0.2 | 74.4 | yes | **yes** | 1.0 |
| none, `IK-Hand` turned 30 / 45 degrees | 6.3 | **yes** | no | |

### 2.3 Post-run checks (my reruns, `code\rv_run.py`)
- `biped_light` and `body_male_realistic` rerun: response arrays equal to the tester's to 0.0, same best control on every bone.
- Rig unchanged: frozen hash equal, and my own hash (pose channels, custom properties, constraint influences, evaluated matrices) equal.
- Armature: the only bound armature is `CLOUD RIG ...`; the `CMETA ...` metarig is also in each file and was not chosen.
- No dependency-cycle lines in any log (tester's and mine). Split files' size and time unchanged after the runs.

### 2.4 Body against template
The rig is the same template on all four humans; the score changes only on the male, and only by rest geometry:
feet (toe-out 30 degrees, section 2.2), and one hand by a tie. IK ends on arms depend on the body through the bend and the orientation of
`IK-Hand` relative to the arm (A-pose bodies get push components), not through the bend alone. `HipsLower-Spine`'s validity also depends on
the body (pivot 7.3 % light, 9.5 % male).

### 2.5 What an animator would correct on `biped_light` with the proposal as it is
1. `hips`: `DEF-Hips` to `HipsLower-Spine` (or `TORSO-Spine`).
2. `spine1`: `DEF-Spine` to "no own control" (shared `FK-Spine` / `CHST-Spine`, gain 0.5).
3. `spine2`: `DEF-Chest` to "no own control" (shared `FK-Chest` / `CHST-Spine`).
4-5. `uarm_L/R`: `ROOT-UpperArm` (hidden) to `FK-UpperArm`.
6-7. `thigh_L/R`: `ROOT-Thigh` (hidden) to `FK-Thigh`.
8-9. arm IK ends `IK-Hand.L/R` missing.
10-13. poles `POLE-Arm.L/R`, `POLE-Leg.L/R` missing.
Plus: delete 11 false IK ends (`FRONT-Foot`, `OUTER-IK-Foot`, `RIK-Toes`, `IK-M-Foot`, `P-IK-Foot`, `HeelPivot.R`) and 40 false poles;
add 14 switch properties (hinge, parents, pole follow). **13 corrections on joints and limbs**, 7 of them joints. Male: 10 joints + 4 poles
= 14 (arm ends found there), plus 16 false IK ends.

### 2.6 The tester's proposals
- Visible-collection filter: +4 strict on each CloudRig human; on the other engines' `biped_light` results (their own, unreviewed tables):
  Rigify 21 to 21, ARP 22 to 22, Rig Creator 12 to 12, Mixamo 17 to 19. No loss seen. Risk: a file saved with control collections hidden
  would lose its controls. Tuned on these files.
- Deform-bone filter: no gain here (section 2.2), no loss on the other engines. Not useful alone.
- Not proposed by the tester, suggested by these tests: nudge translations in both signs (or toward the chain root) for the IK rule;
  scale the pole threshold to the step, or pre-bend the chain by the found IK end before testing poles; follow `Armature` target-weight
  drivers in the switch finder and try every integer value of an int switch (`ik_parents_*` has 4); add a "nothing upstream" test before
  the pivot preference. None of these was run on a file I have not looked at, so none is a result.

## 3. Engine facts, corrected (checked by posing on `biped_light` unless stated)
- **Properties** live on one hidden bone `Properties`. IK/FK `ik_left_arm`, `ik_right_arm`, `ik_left_leg`, `ik_right_leg`, `Spine_ik`:
  float, default 1 = IK; SUM drivers on `Copy Transforms IK` influence (and `Limit Scale`), plus scripted-simple weights on the toe's
  `Armature (Toe FK/IK)`. Works with scripts off: `FK-UpperArm` moves no deform bone at IK. **Correction:** `IK-Hand` does **not** move
  the hand in FK state (0.0000 m for a 5 cm move; 0.0498 m in IK).
- **Stretch** off by default: pulling `IK-Hand.L` 10 cm out moves the hand 1.2 mm at `ik_stretch_left_arm` 0, 10 cm at 1.
- **Spine:** `DEF-Hips`, `DEF-Spine`, `DEF-Chest`; gains as the tester wrote (FK: `FK-Spine` 0.5 on `DEF-Spine` and 1.0 on `DEF-Chest`,
  `FK-Chest` 0.5; IK: `CHST-Spine` 0.5 / 1.0, `HIP-Spine` 1.0 on `DEF-Hips` with pivot at mid-spine). Addition: `HipsLower-Spine`
  turns the pelvis 1:1 about the waist on X and Z, 0.5 on twist, does not move the upper body.
- **Root and body:** `root`, `TORSO-Spine`; `TORSO-Spine` Y 0.2 rad turns thigh 0.90 and knee 0.91 in IK (feet stay), 1.00 in FK.
- **Poles:** `POLE-Arm/Leg` is the IK constraint's pole target, always on, `pole_angle` -90 degrees. Its effect on the deform bones is
  mostly removed by the counter-rotate twist handling; it shows only on a bent limb.
- **Parent/follow switches**, all scripted-simple drivers on `Armature` target weights, all work headless: `ik_parents_left_arm` 0 to 3
  (weights one-hot; at 1, 2, 3 `IK-Hand.L` follows a 5 cm `TORSO-Spine` move fully, at 0 not at all); `ik_pole_follow_left_arm` 1: pole
  follows `IK-Hand` 5 cm; `fk_hinge_left_arm` 1: `FK-UpperArm` keeps its rotation when `FK-Shoulder` turns 0.3 rad (0.3 at 0);
  `fk_hinge_neck` the same against `CHST-Spine`.
- **Deform structure:** every `DEF-` bone is a `Stretch To` child of a `STR-` bone, unlocked, in the visible `Deform Bones` collection;
  it keeps its own twist channel (rotating it turns itself 1:1 about Y). Twist from a control reaches only the B-bone curve, which the
  measurer does not read. `FK-UpperArm`/`FK-Thigh` twist reaches the deform bone at 0.10.
- **No custom shapes** on `biped_light` (0 of 242 bones; 24 of 452 on the male): the measurer's shape tie-breaker does nothing on these files.

## 4. Not checked
- Independent tables for `quad_dog`, `wing_bird`, `hand_realistic`, `head_stylized`, `leg_digitigrade`; only `leg_single` re-posed (6 claims hold).
- Whether a two-sided IK nudge or a scaled pole threshold works on rigs I have not looked at.
- B-bone deformation, mesh-level effects.
- Body control on parts without a torso; mirror pairs; timing.
- The other engines' truth tables used in 2.6 (taken as they are).

## 5. Files (all in `engines\cloudrig\review\`)

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)
- `REVIEW.md` (this file); `truth\rv_cloudrig__biped_light.json` (my table).
- `code\`: `run.sh` (runner), `rv_dump.py`, `show.py`, `rv_pose.py`, `an_pose.py`, `check_truth.py`, `make_rv_truth.py`, `rv_score.py`,
  `reana.py` (offline re-analysis with filters), `rankkey.py` (ranking keys), `rv_ikbend.py` (bend and axis variation), `rv_polechain.py`,
  `rv_switch.py`, `rv_facts.py`, `rv_run.py`, `frozen_copy\` (byte-identical copies of `measure_frozen.py`, `score.py`, `truth.py`).
- `out\`: dumps, posing data (`pose_*.json`, `posefoot_*.json`), checks (`check_rv_truth.txt`, `check_tester_truth.txt`), `ikb\` (bend sweep),
  `reana\` (filter runs), `rerun\` (repeat runs). `logs\` for every run.
