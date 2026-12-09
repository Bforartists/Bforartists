# Review: the frozen measurer on Rig Creator 1.5.3 (row `rigcreator`)

Independent review of `..\ENGINE_REPORT.md`. Build `5.4.0 Alpha daac4b00d943`. Everything was rerun with review code in
`review\code\`. The frozen measurer was called unchanged from a byte-identical copy (`review\code\frozen\measure_frozen.py`,
sha256 `5a8c264d...bf99`, same as `code/frozen`). The add-on was not installed or run. Its source was read (unzipped
into this folder for reading, removed afterwards) for property names, defaults and UI labels only.

## Verdict

**Holds (reproduced with review code):**
- Human template, stored file: strict 12 of 22, any route 18 (v1) / 20 (v2), truth in the qualifying list 19, against the tester's tables. Same numbers with my own scorer.
- The measurer's answers are identical on all 7 human bodies (scored with my table: 14 / 20 / 21 on every body).
- Rig unchanged, generated `RC RIG ...` armature picked, no `Dependency cycle` line, repeat runs bit-identical (my reruns equal the tester's arrays exactly on `biped_light` stored, `biped_light` IK state and all 7 chain files: max difference 0.0).
- 250 of 250 drivers invalid without the add-on. A stand-in group makes 229 valid. IK ends 0/4, poles 0/4, IK/FK switches 0/4 on the stored file.
- The stored constraint state is FK, pole off, stretch off. The add-on's defaults are IK, pole on, stretch on.
- `hips` has gain 1.5; `fk_arm_*.001` gives 0.5 on twist; the arm pole and stretch properties are named for the other side.
- Chains: 36 of 36 IK thigh and shin joints are answered with a shapeless helper that passes on the twist axis only; the truth "no own control" holds.
- `leg_pair`: the three controls the inventory tried move nothing when rotated.

**Changes:**
1. **The tested state is not the rig an animator gets.** Not only the add-on defaults: the file's *own* stored property values are IK, pole on, stretch on, arm targets following `Root_hip`, pole follow on. With the add-on installed the file opens in IK. In that state every FK limb control of the measured proposal does nothing (12 of 22 joints). (Finding 1.)
2. **A tool without the add-on can drive this rig.** FK works as stored. IK works when a property group of the same name is registered (no add-on code), or when the 250 driver paths are rewritten from `RGC_Armature_GrupsProps[0].x` to the raw ID-property path `["RGC_Armature_GrupsProps"][0]["x"]`. Measured: 229 drivers valid, and the IK/FK value switches the constraint. The 21 drivers that stay invalid point at constraints that do not exist in the file. They would be invalid with the add-on too. (Finding 2.)
3. **The clavicle and the "any route 20".** The tester's v2 counts `rot_spine_UP.001/.002` as valid clavicle controls. They are the spine2 and spine3 controls: they turn spine3 by 1.0 as well. The tester's upstream rule was empty because this template's deform bones have no deform parents. My check uses anatomical upstream lists, and it rejects them. Two clavicle readings are valid: `def_shoulder_*.001` has no own control (head rule), and `def_shoulder_*.002` is turned 1:1 by `shoulder_*` (engine design). Strict is 12 or 14, any route 18 or 20.
4. **Body control:** the measured `Root_hip` is the centre-of-gravity control. In the add-on state it moves the body and the IK hands while the IK feet stay. `Root_move` is the master. I score the body right; the tester scored it wrong.
5. **IK state score:** the tester's "strict 4 of 22" in the IK state was scored against the FK primaries. Against the IK route it is 12 of 22, and the same with the stand-in group as with the tester's emulator (arrays identical).
6. **Pole misses on the chains:** the 1 % nudge is the cause for 11 of the 16 misses. It is refuted for 5: the digitigrade leg, the horse hind legs and the dragon hind legs. On those bent legs the knee moves 0.156 to 0.334 of the nudge, which is over the rule's 0.15, at every step size. This also explains the tester's "dragon hind legs: unknown".
7. **The hips truth depends on the body:** `rot_spine_DOWN.002` turns the pelvis about a point 0.072 H from its head on `biped_light` and `biped_heavy`, but 0.089 to 0.090 H on `body_female_realistic` and `body_male_stylized`. There it fails the 0.08 H pivot limit on the bend axes and passes on twist only. The tester's verifier accepted it on those bodies because it accepts a primary that passes on one axis.

**Unproven:** anything that needs the real add-on (its UI, IK/FK snapping operators, its own load behaviour); the stretch swap by posing (read from the drivers only); fingers and face.

## Corrected score tables

### Human template, `biped_light` (22 joints). H = 1.81 m.

| measurer run (state of the rig) | truth table, route | strict | valid | any route | + whole-body for hips | truth in qualifying | IK ends | poles | switches | body |
|---|---|---|---|---|---|---|---|---|---|---|
| stored file (FK, no add-on), tester run = review rerun | tester v1, FK | 12 | 18 | 18 | 18 | 19 | 0/4 | 0/4 | 0/4 | `Root_hip` (tester: wrong) |
| same | tester v2, FK | 12 | 20 | 20 | 21 | 19 | 0/4 | 0/4 | 0/4 | same |
| same | **review, clavicle = .002, FK** | **14** | **20** | **20** | **21** | **21** | 0/4 | 0/4 | 0/4 | **right** |
| same | review, clavicle = .001, FK | 12 | 18 | 18 | 19 | 19 | 0/4 | 0/4 | 0/4 | right |
| stand-in group, add-on state (IK, pole on, stretch on) | **review, IK** | **12** | 12 | 12 | 13 | 15 | 0/4 | **4/4** | 0/4 | `Root_move` (master, not COG) |
| stand-in group, FK set (`*_ik_fk = 0`) | review, FK | 14 | 20 | 20 | 21 | 21 | 0/4 | 0/4 | 0/4 | right |
| stored-run proposal used on the add-on state | review, IK | **8** | 8 | (20 counting FK controls that do nothing in IK) | | 9 | 0/4 | 0/4 | 0/4 | right |

- Evaluations and time: stored 8006 / 31.7 s, IK state 7865 / 27.7 s, FK set 8005 / 26.0 s. All runs left the rig unchanged and printed no dependency cycle.
- The other six human bodies give the same answers (14 / 20 / 21 / 21 with my table). This is shown from the tester's runs, rescored.

### Chain rigs: poles found by translation step (frozen measurer, `loc_frac` argument of `collect`; code unchanged)

| file | limbs | 1 % (default) | 2 % | 3 % | 5 % | knee displacement / nudge (pole on x) | bend at 1 % (rad) |
|---|---|---|---|---|---|---|---|
| leg_single | 1 | 0 | 0 | 1 | 1 | 0.020 | 0.009 |
| leg_pair | 2 | 0 | 2 | 2 | 2 | 0.020 | 0.011 |
| leg_digitigrade | 1 | 0 | 0 | 0 | **0** | **0.156** | 0.010 |
| quad_dog | 4 | 0 | 0 | 4 | 4 | front 0.023, hind 0.097 | 0.009 |
| quad_horse | 4 | 0 | 2 | 2 | **2** | front 0.035, **hind 0.212** | 0.020 / 0.022 |
| wing_bird | 2 | 0 | 0 | 2 | 2 | 0.063 | 0.008 |
| wing_dragon | 4 | 2 | 2 | 2 | **2** | front 0.116, **hind 0.334** | 0.024 / 0.026 |
| total | 18 | **2** | 6 | **13** | 13 | | |

IK ends stay 18/18 at every step. Costs of a larger step:
- From 2 % on, the shapeless pole parent `cont_ik_*.002` is also reported as a pole on every rig.
- On the horse, the IK target `cont_ik_front_thigh.*.003` is also reported as a pole.
- On `leg_pair` the body control changes from `FKhips.001` (right) to `cont_ik_thigh.L.003` (wrong).

Chain FK scores: I re-posed the tester's primaries at 0.1, 0.3 and 0.4 rad on `quad_dog` (22 of 22 pass) and `wing_dragon` (44 of 44 pass). The other chain scores are the tester's and were not rescored.

## Findings by importance

### 1. The measured rig is frozen in a state the add-on would never show (confirmed, and stronger than reported)
- From the file:
  - `rot_arm_L.001 "Copy Transforms.001"` (the IK copy) has influence 0.0. The "IK.001" constraint with the pole on `ik_arm_L.002` has influence 0.0. `use_stretch` is False. `ROOT_POLE*` Copy Transforms is 0.0. The arm targets' Armature constraint weights are on `Root_move`.
  - The stored `RGC_Armature_GrupsProps[0]` values are `arm_ik_fk_L/R = 1.0`, `leg_ik_fk_L/R = 1.0`, `arm_rot_* = 1`, `leg_rot_* = 1`, `*_stretch_to_* = 1`, `arm_followed_* = 1` (= `ROOT_HIP` in the add-on's index list), `leg_followed_* = 0` (`ROOT_MOVE`) and `*_pole_followed_* = 1`.
- From the add-on source: the defaults are `arm_ik_fk = 1` (IK), `arm_rot = True`, `arm_stretch_to = True`, `arm_followed = 4` (`ROOT_ARM`) and `leg_ik_fk = 1`. There is no load handler that sets the rig.
- With my stand-in group, Blender's own evaluation changes 99 driven values from the stored ones. Among them: all IK copies go 0 to 1, the poles and stretch go on, the arm targets move to `Root_hip`, the pole follow goes on, and 12 mouth-corner constraint values change.
- So the file holds two contradicting states. Without the add-on you get the constraint state (FK). With the add-on, the property state takes over (IK, with the arm target following `Root_hip`). Why the two differ in the saved file was not checked.
- What it means for the animator: someone who opens this file with Rig Creator gets IK arms and legs. In that state `fk_arm_*`, `fk_leg_*`, `root_arm_*` and `root_leg_*` move nothing. A proposal measured on the stored file puts 12 of the 22 joints on controls that do nothing for that animator (route=ik row above: strict 8). The rest pose differs by at most 0.44 mm between the two states.

### 2. Without the add-on the rig can still be driven (new)
- FK works as stored.
- **Stand-in group** (`code\rc_common.py`, own code): register a `PropertyGroup` with the stored keys as `Object.RGC_Armature_GrupsProps`, then reopen the file. Result: 229 of 250 drivers valid. The scans and the measurer runs in the IK and FK states use this.
- **No class at all** (`code\rawpath.py`, in memory, not saved): rewrite each driver variable path to `["RGC_Armature_GrupsProps"][0]["<key>"]`. Result: 229 of 250 valid. `rot_arm_L.001` IK copy influence is 1.0. Setting the raw value to 0 gives 0.0. The 21 drivers that stay invalid in both cases drive `pose.bones["ik_arm_L.003"].constraints["Armature"]`, `ik_leg_*`, `subeyes` and `ik_thumb_*.002 "IK"`. Those constraints do not exist (the real Armature constraints sit on `ik_arm_*.003.001` and `ik_leg_*.005` and have their own, valid drivers).
- The follow drivers are simple expressions (`arm_followed_L == 1`). They evaluate with scripts off.
- The frozen measurer still lists 0 switches in either case. Its switch finder accepts only `["prop"]` and `pose.bones[..]["prop"]` paths.

### 3. Truth table: mine against the tester's (written blind, posed at 0.1 and 0.4 rad, three states)
- How I wrote it: my table (`truth\review__biped_light.json`) was written from the rig dump, the driver table and three full posing scans before I opened the tester's table. The scans rotate every non-deform bone about every free axis at 0.1 and 0.4 rad, and translate it by 1 % and 5 % of H. The states are stored, stand-in IK and stand-in FK (`out\scan_bl_*`). Rule (c) uses anatomical upstream lists (`code\joints.py`). The parent walk is empty on this template, which is why the tester's rule (c) never fired.
- Result: 22 of 22 joints have the same bone and FK primary, except the clavicle bone choice. The IK primaries match for the limbs.
- Disagreements, and who is right:
  - **Clavicle bone:** both readings are valid.
    - `def_shoulder_*.001` has no Copy Transforms. It is parented to the chest (`cont_spine.004`) and only stretches to `cont_shoulder_*.001`, so it is a chest-to-clavicle connector. Nothing turns it without the chest.
    - `.002` is turned 1:1 on all axes by `shoulder_*` (Torso collection), and nothing upstream moves.
    - I chose `.002` (engine design). The `.001` reading is in `truth\review__biped_light__clavA.json`.
  - **v2 clavicle "valid" `rot_spine_UP.001/.002`:** I am right. They turn `def_spine.004` by 1.0 (spine3 control).
  - **v1/v2 upper arm "valid" `shoulder_*`:** I am right. It turns the clavicle segment 1:1 (it is the clavicle control carrying the arm).
  - **v1/v2 foot (IK) "valid" `rot_ik_leg_*` (and the v2 additions `rot_ik_leg_*.002-.004`, `ik_leg_*.005`):** I am right. The foot roll bends the shin by 0.2 to 0.3 (heel pivot). `ik_leg_*.005` bends the shin by 0.6 to 1.0 on two axes.
  - **v2 hand (IK) "valid" `ik_arm_*.003.001`:** it passes on one axis only (Z), so it is partial.
  - **Body:** `Root_hip`, not `Root_move` (finding 4 of the verdict).
  - **`Root_move` for the hips:** whole-body, not a reject. It passes on Z (rotation about the vertical through the floor point).
- Checks of v1/v2 against my scans: v1 101 claims, 13 flags; 6 of them are one-axis hinge primaries (elbow, knee, foot X), which are fine. v2 249 claims, 121 flags, mostly `body_like` and twist-only `partial` entries that fail rule (c). See `out\truth_comparison.txt`.
- Primary choices I would keep against the measurer:
  - `fk_arm_*.001` over `root_arm_*`. Both work in FK. `root_arm` is the limb root, and in IK it does nothing.
  - `fk_leg_*.001` over `root_leg_*`, for the same reason.
  - `fk_leg_*.004` over `rot_feet_*`. `rot_feet` is a toe tweak that works in both routes, which makes it the IK-route primary.

### 4. The measurer's misses and their causes (tested)
- **hips → `Root_hip`:** truth question plus a measurer rule. The tester's cause is confirmed: a whole-body root passes 1:1 at pivot 0. A copy that drops controls moving ≥95 % of the tracked bones outside the joint's subtree (proposal B below) turns this into `rot_spine_DOWN.002`.
- **spine1 → `Root_move`:** measurer rule, confirmed. No control turns `def_spine.002` without the pelvis. Even with proposal B the measurer then names `rot_spine_DOWN.001`, which turns the pelvis too, so the miss remains.
- **Upper arm, thigh, toe:** confirmed. Another valid control is ranked first because it passes on 3 axes: `fk_arm .001` twist is 0.5 and `fk_leg .001` twist is 0.35, both split over two segments.
- **IK ends 0/4:** confirmed. The nearest deform ancestor of `def_hand_L`, `def_arm_DOWN_L.001` and `def_arm_UP_L.001` is none; for `def_feet_L.001` it is `def_hip_L`. The chain walk is empty or one bone long in both states.
- **Poles 0/4 in the stored state:** cause confirmed (no IK in that state). In the IK state 4/4 are found, but through the forearm and shin twist pairs (`def_arm_DOWN_L.002` → `.001`), not through the limb chain. The hidden `ROOT_POLE*_2` bones are reported as poles as well.
- **Chains, 36 IK thigh/shin:** confirmed.
  - The measurer names `cont_ik_<b>.002` (thigh) and `ik_<b>.002` (shin). Both are shapeless, both channel Y only, both ratio 1.0, on all 7 files.
  - The shaped `cont_ik_<b>.001` and `ik_<b>.001` turn nothing when rotated. So "no own control" is right.
  - A copy that drops a multi-axis control passing on one axis only (proposal A) answers "none" on all 36 and changes no other chain joint.
- **Chain poles:** see the table. The 1 % nudge is confirmed for 11, refuted for 5 (finding 6 of the verdict).
- **`leg_pair` inventory observation:** confirmed and explained.
  - The probe's filter (visible, a parent, a custom shape, a free rotation axis) leaves `cont_ik_thigh.L.001` (limb root), `ik_thigh.L.001` (Y only) and `cont_ik_thigh.L.004` (pole).
  - Rotated by 0.3 rad on every free axis, they move nothing: an IK chain with a pole fixes the limb.
  - The leg moves when the foot target `cont_ik_thigh.L.003` is translated (1:1) or rotated (foot 1:1), and when `FKhips.001` is rotated. The filter excludes both: the target has no parent, and `FKhips.001` has neither a parent nor a shape.
  - The right-side IK controls, `FKtoe.*` and `FKhips.001` have no custom shape.
  - So the rig works. Its working controls are translation controls or shapeless.

### 5. Engine facts that were wrong or incomplete in the report
- **Stored property values:** IK, pole on, stretch on, arm follow `Root_hip`, pole follow on. The report gives only the stored constraint state (finding 1).
- **Body:** `Root_hip` = centre of gravity, `Root_move` = master. "Each translates all 188 deform bones" is true in FK only. In IK, `Root_hip` leaves the IK feet (0.01 of the step) because the legs follow `Root_move`.
- **Left/right quirk:** `arm_rot_R` and `arm_stretch_to_R` drive the left arm, and the reverse; the legs are not swapped.
  - The add-on's own panel labels `arm_rot_L` and `arm_stretch_to_L` as "R" (`HowArm`). A user sees the toggle on the side it acts on. Only the property names are swapped.
  - Posed: setting `arm_rot_L = 0` switches off the right arm's pole. Translating `polearm_R` then moves nothing, while `polearm_L` still bends the left arm.
  - A rig description must map switches by what they drive, not by the name suffix.
- **Dead IK controls by default:** `ik_arm_*.001` and `ik_leg_*.001` (visible, shaped, Y rotation only) move nothing while the pole is on, which is the default. With the pole off, `ik_arm_R.001` Y swings the arm: forearm 1.0, upper arm 0.5. The same holds for the shaped `ik_<b>.001` on every chain rig, which have no pole switch at all.
- **`hips` control:** gain 1.5 and pivot 0.094 H (it pivots at 1.21 m, the waist, while the pelvis head is at 0.96 m). It also turns spine1 by 0.5 (bend) and 1.5 (twist). `shoulders`: spine3 1.5, spine2 0.5.
- **Foot FK control:** it turns the lower shin segment by 0.16 and 0.47 on Y and Z on `biped_light`, and by 0.17 to 0.42 on every axis on `body_female_realistic` (twist share through `cont_leg_DOWN_*.002`, Copy Rotation 0.5). The hand twist goes 0.4 into the forearm.
- **Neck:** `rot_subspine` turns the neck 1:1 only in the stored state. It does not do so with the group's `head = 1`.

## Hand corrections on the biped, if the proposal is used as it is

| case | joints to correct | which |
|---|---|---|
| stored file, FK (what was measured), my table | **2** required (+6 landing on a valid non-FK-chain control) | `hips` (`Root_hip` turns the whole body), `spine1` (`Root_move`); optional: `root_arm_*`, `root_leg_*`, `rot_feet_*` instead of the FK chain controls |
| same, the clavicle read as `.001` | 4 | the above + `clav_L/R` (`rot_spine_UP.002` is the chest control) |
| file as the animator gets it with the add-on (IK), proposal from the stored run | **14** joints + 4 IK ends + 4 poles + 4 switches missing | `hips`, `spine1`, and on both sides `uarm`, `farm`, `hand`, `thigh`, `shin`, `foot` (FK controls that do nothing in IK) |
| add-on state, measurer run in that state (stand-in) | **10** joints + 4 IK ends missing | `hips`, `spine1`, `uarm_*` → `cont_arm_UP_*.001` (twist helper), `farm_*` → `ik_arm_*.003.001` (hidden target parent), `thigh_*` → `root_rotation` (whole body), `shin_*` → `ik_leg_*.005` (hidden target parent) |

None of the cases reaches zero corrections, so the pass mark is not met on this engine. The number that matters is the 14 or 10 of the add-on state, not the tester's 2.

## The tester's proposals

All tests below used copies with new names (`code\measure_review_p3a.py` sha256 `ce09e4f7...7f3a`, `p3b` `348bd6cf...641c`). Only `analyse()` was rerun offline on the saved measurements, and **the rules were tuned on these Rig Creator files**. Other engines' numbers use their testers' tables, which I did not review, so read them as relative only.

- **Reject one-axis passes of a multi-axis control (A):**
  - Rig Creator: chains +36 (all IK thigh and shin), human IK state 12 → 18. Nothing else changes.
  - Other engines (frozen → A, strict): Rigify `wing_bird` 21 → 19; ARP `head_stylized` 3 → 2; CloudRig `quad_dog` 20 → 22, `wing_bird` 18 → 19, `biped_heavy` 15 → 16. All other tested files are unchanged.
  - Helps here, mixed elsewhere.
- **Also reject a control that moves ≥95 % of the tracked bones and bones outside the joint's subtree (B = A + this):**
  - Rig Creator human: stored 14 → 15, IK state 21 of 22.
  - Other engines it hurts more: heads −3 (Rigify), −2 (ARP), −2 (CloudRig); hands −1 each; Rigify `biped_heavy` −1.
  - An unrestricted version (no subtree test) also broke the root joint of every chain file (`spine.01`, `hips`, `forearm`, `shin`, `chest`).
  - Not recommended as is.
- **Read object property groups for switches:** the mechanism works (finding 2). But the paths need either a registered stand-in type or rewritten driver paths. Both are design decisions with side effects: a class named after a third-party add-on's group, or edited driver data. Not implemented in a measurer copy.
- **Deform hierarchy from Copy Transforms / Stretch To:** would be needed for IK ends on this template. Not tested. It should not affect Rigify, whose DEF bones are parented.
- **Scale the pole nudge:** 2 → 13 of 18 at 3 %, with the costs listed under the chain table. It cannot fix the 5 bent-leg misses. Those need a rule that lets an end bone that does not move at all (a world-space IK target) close the chain, or that measures the knee motion relative to the bend.
- **No body control for parts without a torso:** agreed. Not tested.

## Post-run checks
- Rig unchanged: True in all 31 review measurer runs.
- Armature: the `RC RIG ...` armature of the bound mesh in every run.
- `Dependency cycle` lines: 0 in all review logs.
- Repeat runs bit-identical to the tester's: `biped_light` stored and IK state, and all 7 chain files at 1 %.
- Frozen file hash unchanged before and after.

## Not checked
- The real add-on: it was not installed. Not checked either: whether drivers rewritten to raw paths still work with it; its IK/FK snap operators; why the file stores two different states.
- Stretch-swap and follow switches were not posed; they were read from the drivers and the UI source only. Not checked: the IK stretch factor value.
- The IK state on the other six human bodies.
- Fingers (30 joints per human), face, jaw, eyes.
- Mirror pairs.
- `wing_bird`, `quad_horse`, `leg_*` FK chain primaries were not re-posed (only `quad_dog` and `wing_dragon`).
- The other engines' truth tables behind the proposal test.

## Files (all in `engines/rigcreator/review/`)

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)
- `REVIEW.md` (this file)
- `truth\review__biped_light.json` (clavicle `.002`), `truth\review__biped_light__clavA.json` (clavicle `.001`)
- Code in `code\`:
  - `run.sh`: run wrapper.
  - `rc_common.py`: stand-in group.
  - `rdump.py`, `q.py`, `drv_summary.py`: rig and driver dumps.
  - `standin_drivers.py`, `rawpath.py`: finding 2.
  - `rcscan.py`, `joints.py`, `analyse_scan.py`, `analyse_chain.py`, `raw.py`, `check_truth.py`: posing scans and their analysis.
  - `make_truth_review.py`, `compare_truth.py`: truth tables.
  - `run_frozen.py`, `score_review.py`, `reanalyse.py`: measurer runs, scoring, offline reanalysis.
  - `poles.py`, `pole_detail.py`: pole tests.
  - `frozen\`: byte-identical copy.
  - `measure_review_p3*.py`: proposal tests.
- Output in `out\`:
  - `scan_*`: posing scans.
  - `r{stored,standin,standin_fk}_*`: measurer runs on the biped.
  - `loc00{1,2,3,5}_*`: chain runs per step.
  - `p3*_*`, `lo*_*`: proposal tests.
  - `scores.txt`, `truth_comparison.txt`, `poles.txt`, `pole_detail.txt`, `drivers_biped_light.txt`, `standin_drivers.json`.
