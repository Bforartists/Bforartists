# Review: Rigify, frozen measurer (tester's ENGINE_REPORT.md)

Reviewer's own scripts and outputs are in this folder (`code/`, `out/`, `logs/`). Build `5.4.0 Alpha daac4b00d943`, background
mode, factory startup, own user-resources folder, nothing saved. The tester's files and the frozen measurer were not changed
(frozen hashes re-checked, all equal to `SHA256.txt`). My measurer runs use a byte-identical copy (`code/frozen_copy/`, sha256 5a8c264d...bf99).

## Verdict

- **Holds:** IK ends 4/4, IK/FK switch found on every limb and working with scripts off, poles 0 of all and its cause, rig unchanged,
  right armature, no dependency cycles, repeat runs bit-identical, every limb, wing and finger joint right, body control `torso`.
- **Changes (small):** human strict score is **20, 20, 20, 20** of 22 with my table, not 21, 21, 20, 20. The one difference is the
  `hips` primary: by the guide's own rule 2 it is `spine_fk` (a lower-reaching control that passes), `torso` is valid. Two valid
  answers; lenient ("valid") column 21, 21, 20, 20 as the tester has it.
- **Changes (cause):** the hips flip is not a body property. It depends on how far the pelvis head sits from the **root bone's**
  vertical axis (not the world axis), and that changes with pose: moving `torso` by 15.6 mm flips `biped_light` to `root`;
  moving it 16 mm flips the male body back to `torso`. Moving the whole object changes nothing.
- **Inconsistent truth convention:** the tester used the reversed reading (pivot at the bone's tail) for the quadruped's rear
  trunk but the forward reading for the human lower spine, although it is the same Rigify mechanism (FK chain hanging down from the
  torso pivot). Under one convention for both: human `spine1` = `spine_fk.001` (pivot reading) or null (forward); dog rear trunk
  = `spine_fk.004..007` (pivot) or `torso`, null, null, null (forward). This does not change the human score, it changes the dog by one.
- **Dog: 8 or 9 of the 9 misses are real**, depending on the convention; under the tester's own convention all 9 are real.
  One scored dog joint (`tail2`, `DEF-spine.002`) has **no weights** in `quad_dog`; by the rule used for the pinky tips it should not be scored (29 joints).
- **The tester's proposal** (parent unmoved + twist-only is partial), tried in a copy on the saved data, TUNED ON THESE FILES:
  humans 22/22 on all four, dog +1 (21 to 22), **bird -1 (21 to 20)**, other files unchanged. It does not fix the tail and trunk;
  it removes the truth control from the qualifying list on reversed chains (dog 28 to 24, bird 28 to 22).
- **Unproven / not rechecked by me:** leg, digitigrade, hand and head numbers (I reproduced the scoring with the tester's tables,
  I did not pose those files); `biped_heavy` and the female body were rescored with my `biped_light` table without own posing.

## Corrected score table (frozen measurer output, rescored with `code/rscore.py`)

| file | joints | tester strict | reviewer strict | reviewer valid | change and reason |
|---|---|---|---|---|---|
| `biped_light` | 22 | 21 | **20** | 21 | hips: primary `spine_fk` (rule 2), measured `torso` is valid |
| `biped_heavy` | 22 | 21 | **20** | 21 | same (table not re-posed on this file) |
| `body_male_realistic` | 22 | 20 | 20 | 20 | hips `root` (twist-only partial) wrong in both tables |
| `body_female_stylized` | 22 | 20 | 20 | 20 | same (not re-posed) |
| `quad_dog`, pivot reading (tester's) | 30 (29 weighted) | 21 | **20** | 21 | `chest`/`spine_fk.008` two valid answers; I put `chest` (main collection) as primary |
| `quad_dog`, forward reading (human rule) | 30 (29 weighted) | | 21 | 22 | trunk1 (`DEF-spine.004`): `torso` is the only bend-axis pass, measured `torso` |
| `wing_bird` | 28 | 21 | 21 (pivot) | 21 | not re-tabled; forward reading would make trunk1 valid (see 3) |
| leg, digitigrade, hand, head | 4, 4, 17, 5 | 3, 4, 17, 3 | not checked | | |

Hand corrections (22 minus any route): humans 2, 2, 2, 2 strict (1, 1, 2, 2 lenient, as the tester has).

## Findings, by importance

### 1. Truth tables

**Own table for `biped_light`** (`truth_review_biped_light.json`), written from my dump (`out/dump_rigify__biped_light.txt`) and my
own sweep before I opened the tester's table: every non-DEF/ORG/MCH bone with a free rotation channel, every free local axis,
steps 0.1, 0.2 and 0.4 rad, IK default and all `IK_FK` = 1 (`code/rsweep.py`, analysis `code/ranalyse.py`, 936 poses). One change
to the guide's definition: "nothing upstream" uses the anatomical chain written per joint (`code/joints_human22.json`), because
Rigify limb DEF bones hang on `ORG-` bones (`DEF-thigh.L` parent `ORG-spine`, `DEF-upper_arm.L` and `DEF-shoulder.L` parent
`ORG-shoulder.L` / `ORG-spine.003`), so a deform-parent test sees nothing for any limb.
All verdicts were identical at the three step sizes except `foot_heel_ik`/`foot_spin_ik` on the IK thigh (pass at 0.1 and 0.2 rad
with ratio 0.85, fail at 0.4: an IK swing, rejected).

Entry-by-entry against the tester's table (22 joints, FK and IK primary):
- **20 of 22 primary claims agree exactly**, IK route included (`hand_ik`, `foot_ik`, `toe_ik`; null for upper arm, forearm, thigh, shin).
- `hips`: tester `torso`, `spine_fk` partial. My sweep: `spine_fk` passes X, Y, Z (pivot 7.3 % of height on X and Z: it turns the
  pelvis bone about its upper end, 13 cm away), `torso` passes X, Y, Z (pivot 3.6 %). Guide rule 2 gives the hips joint to a
  lower-reaching control when one passes, so `spine_fk` is primary and `torso` valid. The tester's check had `spine_fk` just
  outside 8 %. Both valid; which one is "the animator's" is a design call (Rigify's `hips` control turns the pelvis about a pivot
  25 cm higher and passes on twist only).
- `spine1`: both null in the forward reading. But in the reading the tester applied to the dog (tail pivot), `spine_fk.001` turns
  `DEF-spine.001` 1.00 about its upper end on X and Z with `DEF-spine.002` still (0.00 / 0.003). Rigify's FK spine below the torso
  pivot (`hips`/`chest` head = `DEF-spine.002` head) is reversed in the human exactly as in the quadruped.
- Lenient entries the tester's check let through because of the ORG-parent gap, all failing the anatomical test: `spine_fk.003`
  as valid for both clavicles (turns `DEF-spine.003` 1:1), `torso` as valid for both thighs (turns `DEF-spine`), and the partial lists
  of clavicle, upper arm and thigh (`root`, `torso`, `chest`, `spine_fk.002`, `shoulder.L`, ...). They do not change any score here
  (the measurer picks `shoulder.*`, `thigh_fk.*`), but a `valid` column built from them is not sound.
- Tolerance: with the anatomical upstream test, tightening 8 % to 5 % removes only `spine_fk` from hips and `torso` from dog trunk1;
  3 % also removes `torso` from hips. The 8 % is generous mainly in combination with the missing upstream test.

**Dog** (own tables `truth_review_quad_dog_pivot.json`, `..._forward.json`, from `out/sw_quad_dog`, 1122 poses, before reading the
tester's dog table): limbs, chest, neck, head and the tail controls agree with the tester's. Details:
- The tail's DEF bones point towards the body (head at the outer end), so pivot at the bone's tail is anatomically right for the tail.
- Tail: `spine.003` passes 3 axes on tail1; `spine.002`, `spine.001`, `spine` pass **X only** on tail2..4 (their Y/Z also turn the next
  segment towards the body by 0.91 and 0.42, because each DEF bone's outer end hangs on the next control's tweak). By the tester's own
  sweep rule (one axis = partial) those three primaries rest on one axis. Still the designed controls; kept as primary.
- `DEF-spine.002` (tail2) has **no vertex weights** (`w=0` in my dump). The measurer tracks it only as a pass-through bone.
- Rear trunk: pivot reading `spine_fk.004..007` pass X and Z (agree with the tester). Forward reading: `torso` passes 3 axes on
  trunk1 (pivot 7.1 %), trunk2..4 have no control (twist-only tweaks).
- `spine5`/chest: `chest` and `spine_fk.008` both pass X and Z exactly; the tester chose `spine_fk.008`, I chose `chest` (main
  `Spine` collection, rule 3). Two valid answers.
- Bird (not re-tabled, sweep `out/sw_wing_bird`): same structure. In the pivot reading `spine_fk.004` and `spine_fk.006` pass X only
  (their Z turns the next segment by 0.16 and 0.15); in the forward reading `spine_fk.004` and `torso` both pass 3 axes on trunk1.
  The bird's trunk truth is thinner than the dog's.

**How many of the 9 dog misses are real:** measured answers: tail1 `tweak_spine.003`, tail2 `hips` (state 1), tail3 `spine_fk.005`
(state 1), tail4 `spine.003`, trunk1..4 `torso`, neck2 `neck`. Every one fails my posing test on its bend axes (they qualify in the
measurer only through the twist channel or by carrying the segment's parent). Pivot reading: **9 real**. Forward reading: **8 real**
(trunk1 `torso` becomes right). If `tail2` is dropped as unweighted, 8 of 29 or 7 of 29.

### 2. Causes of misses (tested)

| cause given by the tester | test | result |
|---|---|---|
| spine1/neck2: no test that the deform parent stays still | P1 alone on saved data: spine1 and neck2 become right on all files | **confirmed** |
| hips flip: `root` pivot below 1 % of height on the bodies, 20 mm on `biped_light` | `code/rmeasure_pre.py`: torso moved -15.6 mm in Y on `biped_light` (pelvis 4.4 mm from root axis): hips `torso` -> `root`; male torso +16 mm (20.4 mm): `root` -> `torso`. Object moved 0.36 m: no change. A 10 mm sideways move also flips spine1 from `root` to `torso` | **confirmed, wording corrected**: root bone axis, not world axis; pose-dependent, not body-dependent |
| tail misses: twist channel gives ratio 1, pivot 0 | measured winners all pass only channel 1 (twist) or carry; P2 removes them | **confirmed**, but P1 then rejects the truth controls (reversed DEF parenting) |
| rear trunk: `torso` carries all, ranked first | `torso` wins on 3 channels (trunk1, 2, pivot 7.1 %) or on twist only (trunk3, 4) | **confirmed** |
| poles: `pole_vector` drives a mute, not an influence | see 4 | **confirmed** |
| jaw two valid answers, leg toe IK | not tested | not checked |

### 3. Post-run checks
Re-ran the frozen measurer myself on `biped_light`, `quad_dog`, `body_male_realistic` (`code/rmeasure_full.py`): response arrays
**bit-identical** to the tester's (max difference 0.0), best control equal for 35/35, 46/46, 144/144 bones, evaluations equal
(2690, 2675, 4866), `unchanged True`, armature `RIG ...` each time. No "cycle" line in any of the tester's or my logs. The
offline re-analysis route (saved meta + npz through `analyse`) reproduces the tester's stored analysis exactly (35/35, 46/46).

### 4. Engine facts, checked by posing
- **IK/FK:** `IK_FK` on `upper_arm_parent.*` / `thigh_parent.*`, 0 = IK (default). FK controls turn nothing in the IK state and 1:1
  in FK (sweep). Works with scripts off. Confirmed.
- **Poles:** confirmed. `pole_vector` (bool, default False) drives the **mute** of `IK` and `IK.001` on `MCH-forearm_ik.*` /
  `MCH-shin_ik.*` and the **hide** of the pole control. Off: `IK` live, `IK.001` (pole target) muted, pole control hidden and dead
  (5 % nudge: 0.0 rad anywhere). On: swapped, pole nudge turns the forearm 0.15 rad and the shin 0.10 rad with the end fixed
  (`code/rpole.py`, `out/pole_biped_light.json`). The measurer's switch record shows `changes_influence False` for all four
  `pole_vector`s, so it never flips them.
- **Knee/elbow aim when the pole is off (new):** the only free channel of `thigh_ik.*` / `upper_arm_ik.*` (Y) swings the chain
  plane: shin and forearm turn 1.0 per radian. The tester calls these "not own controls" (true for the joint test) but in the
  shipped state they are the knee/elbow direction controls. The measurer finds neither them nor the pole.
- **Stretch:** confirmed and quantified (`code/rdbg_stretch.py`, `out/stretch_biped_light.txt`): with `IK_Stretch` 1 (default)
  the limb follows the IK end without limit (pull 30 % of limb length: limb length 1.30, arms and legs); with 0 it stops at full
  extension (1.036, the rest bend straightened). Works with scripts off.
- **What it means for a rig description:** a Rigify rig ships in a state where (a) the pole control exists but is dead and hidden,
  (b) the knee/elbow plane belongs to the IK root's twist, and (c) the IK end stretches the limb. A description must therefore carry
  the switch state as a precondition of each control (pole entries valid only with `pole_vector` = 1; knee-aim = `thigh_ik` Y when 0),
  and a write-back that places an IK end must either keep the target within reach or set `IK_Stretch` = 0, or it will silently
  lengthen the limb. Switches that act through mutes (and through `SWITCH_PARENT` target weights: `IK_parent`, `pole_parent`,
  `torso_parent`) are invisible to an influence-only switch finder.
- **Spine:** corrected. The lower FK chain is reversed: `spine_fk` turns `DEF-spine` and `spine_fk.001` turns `DEF-spine.001`
  about their upper ends (pivot 0), carrying the pelvis and legs; `spine_fk.002`/`.003` are forward. "`DEF-spine.001` has no own
  control" holds only in the forward reading. `chest` gain 0.5 per segment, `hips` twist-only on the pelvis: confirmed.
- **`spine_fk.002/.003` visible animator controls:** confirmed: collection `Torso (Tweak)` is visible, bones not hidden, selectable,
  custom shapes, no locks. Caveat: they live in the Tweak collection with the twist-only `tweak_spine.*`; the main `Torso`
  collection holds `torso`, `hips`, `chest`, `neck`, `head`.
- **Root and body:** `torso` body control, `root` world root: confirmed (body ranking `torso`, `root` on every run I made).

### 5. Body against template
The human scores differ only by the hips flip, and that is set by the pelvis-to-root-axis distance against 1 % of height (20.0 mm
vs 17.9 mm on `biped_light`, 4.4 mm vs 16.7 mm on the male body), which a 1.6 cm torso move also changes. So the difference is
neither body shape nor template: it is a threshold in the measurer meeting the rest position. Everything else on the 22 joints is
equal across the four files, as the tester says.

### 6. What an animator would correct on `biped_light` if the measurer's description were used as it is
Joints (the pass-mark count): **1** (`spine1` -> the world `root`; must become none or `spine_fk.001`), **2** if `hips` = `spine_fk`
is required (`torso` is valid). Bodies: 2 (hips `root`, spine1 `root`). Beyond joints, in the same output:
4 pole controls missing (and the `pole_vector` switch not listed as needed), 6 false IK ends (`foot_spin_ik.*`, `forearm_tweak.*`,
`shin_tweak.*`), 10 joints recorded at state 1 = all switches flipped (spine2, spine3, uarm_L, farm_L, hand_L, foot_L, toe_L,
hand_R, foot_R, toe_R; state 1 also sets `IK_Stretch` 0, `FK_limb_follow` 1, `neck_follow`/`head_follow` 1), and the knee/elbow
aim controls (`thigh_ik.*`, `upper_arm_ik.*`, Y) not described. **21 items, of which 1 joint.** The pass mark (no hand correction)
is not met.

### 7. The tester's proposal, tried (TUNED ON THESE FILES; not a result)
`code/measure_proposal.py` (sha256 a1ad96c2...40d2) = frozen file with `analyse()` changed only: P1 a channel qualifies only if the
nearest tracked deform parent (the measurer's own tree) turns < 0.1 x step; P2 a control whose qualifying channels are all about the
bone's long axis is twist-only: variant A ranks it last, B never returns it as best. Re-run offline on the tester's saved data
(`code/reanalyse.py`), scored with the tester's tables:

| file | frozen | P1 | P2B | P1+P2A | P1+P2B | qualifying list holds truth (frozen -> P1+P2) |
|---|---|---|---|---|---|---|
| 4 humans | 21, 21, 20, 20 | 22, 22, 21, 21 | 21, 21, 21, 21 | 22 x 4 | 22 x 4 | 22 -> 22 |
| `quad_dog` | 21 | 22 | 21 | 22 | 22 | 28 -> 24 |
| `wing_bird` | 21 | 20 | 19 | 20 | 20 | 28 -> 22 |
| leg, digitigrade, hand, fingers x3 | 3, 4, 17, 28/30/30 | same | same | same | same | |
| `head_stylized` | 3 | 4 | 3 | 4 | 4 | |

With my tables: humans 21/22 strict, 22 valid (forward reading); in the pivot reading spine1 becomes `tweak_spine.001`/none, still a
miss. Dog forward reading 25/30 strict, pivot reading 21/30.
- It helps where the DEF hierarchy follows the anatomy (human spine, necks): spine1, neck2, and P2 removes the `root` hips flip.
- It **hurts reversed chains**: Rigify's tail DEF bones are parented tip -> base, so the "parent" of each tail segment is the next one
  outward, which the designed control turns 2 to 3 times; the truth controls leave the qualifying list and the bird loses tail2 and
  tail3. It also does nothing for limbs (no deform parent through `ORG-`), and nothing for any rig whose deform bones are parented flat.
- It does not fix the rear trunk (pivot reading): `torso` still wins trunk1, the rest become none.
- On another engine: likely helpful where deform bones are chained anatomically (plain skeletons), useless where they are flat,
  harmful where deform parenting runs against the control chain. Not tested on any other engine.

## What I could not check
- Leg, digitigrade, hand, head files: not posed by me. Bird: not re-tabled (sweep only). Heavy and female: no own sweep.
- Pole and stretch on dog, bird and digitigrade (only the human biped). Face, fingers beyond the score rerun.
- Which control an animator really picks (hips, chest): a design question the posing test cannot settle.
- The proposal on any engine other than Rigify, and on a file nobody has looked at.

## Files (this folder)

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)
- `REVIEW.md`; `truth_review_biped_light.json`, `truth_review_quad_dog_pivot.json`, `truth_review_quad_dog_forward.json`.
- `code/`: `bf.sh` (runner), `rdump.py`, `rsweep.py`, `ranalyse.py`, `showfails.py`, `joints_human22.json`, `joints_dog_fwd.json`,
  `joints_dog_rev.json`, `joints_bird_*.json`, `rscore.py`, `rmeasure_pre.py`, `rmeasure_full.py`, `rpole.py`, `rdbg_stretch.py`,
  `rcoll.py`, `measure_proposal.py`, `reanalyse.py`, `frozen_copy/measure_frozen.py` (unchanged copy).
- `out/`: dumps, sweeps (`sw_*.json/.npz`), analyses (`an_*`), hips-move runs (`pre_*.json`), full reruns (`rv_*`), pole and stretch
  results, proposal re-analyses (`re_<variant>_<file>.json`). `logs/`: run logs.
