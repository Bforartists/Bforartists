# Review: frozen measurer on Auto-Rig Pro 3.72.37 (`arp`)

Independent re-check of `engines/arp/ENGINE_REPORT.md`. Build `5.4.0 Alpha daac4b00d943`. Frozen measurer copied to
`review/code/frozen_copy/` (sha256 `5a8c264d...bf99`, equal to `SHA256.txt`); the tester's frozen files were not changed.
The add-on was not installed or run. Everything below was posed or measured with my own scripts (`review/code/`).

## Verdict

**Holds:**
- **Joint score on the four human files: 21 of 21 real joints, plus 1 virtual joint.** My own truth table for `biped_light`
  was written from my own posing scan before I opened the tester's table. Its 21 primary controls, its joint bones,
  its body control and its IK ends and poles are the same as the tester's. Rescored with my table, all four human files
  give the same result (`results/rescore_*.json`).
- **IK/FK switch:** `ik_fk_switch` on `c_hand_ik.*` and `c_foot_ik.*` (0 = IK, 1 = FK) works headless with scripts off.
  4 of 4 found.
- **Poles 4 of 4. IK ends 0 of 4. Body control wrong (`c_traj`). Limb mirror pairs 0 of 8.**
- **Rig unchanged, right armature, no dependency cycles.** Repeat runs are bit-identical (I ran them; the tester had not).

**Changes:**
- **"22 of 22" should be reported as 21 of 21 plus 1 virtual.** `spine3` has no bone, and the frozen rule gives it a free
  point. For the cross-engine row: Rigify 21 of 22 includes a real joint with no own control, which is a real
  measurement. ARP's 22nd point is not.
- **Hand corrections: 5 per human file, not 0.** They are the body control and four IK end controls. Add 8 more if the
  description uses limb mirror pairs.
- **Cause of the body miss: refuted as stated.** The cause is not the world-space IK targets. In the "all switches
  flipped" state the measurer also sets `elbow_pin` and `leg_pin` to 1. That pins the elbows and knees to targets under
  `c_pos`. With only those 4 pin drivers removed (in memory), the frozen measurer names `c_root_master.x` on the biped,
  the dog and the bird. So this is a measurer fault, not a truth question.
- **Cause of the IK-end miss: confirmed, but incomplete.** It is confirmed for the legs. The arms have a second cause.
- **Mirror cause found.** The tester had not looked for it.
- **Dog IK end checks: these are a fault of the check, not of the rig.** The four checks that stayed failed use the
  wrong chain root for ARP's three-bone dog legs.
- **"Wrong switch state: 0 cases" is wrong by the RUN_PLAN definition.** 12 of 21 real joints on the biped are reported
  at state 1, where every switch is flipped.
- **Engine facts corrected:** `head_free` (the values are the other way round), the `1-var` expressions, and the pole
  driver path. See section 4.
- **The tester's `valid` and `partial` lists are wrong as data (37 entries).** They do not change any score.

**Unproven (not re-checked by me):** the joint scores on the non-human files (bird 43/43, dog 25/26, hand 18/19,
legs 3/4, head 3/5). I did not write my own tables for them.

## Corrected score table (human files; the frozen measurer's output did not change)

| File | Real joints right | Virtual | Strict as reported | In qualifying list | Body | IK ends | Poles | IK/FK switches | Limb mirror pairs | Hand corrections |
|---|---|---|---|---|---|---|---|---|---|---|
| `biped_light` | 21/21 | 1 (`spine3`) | 22/22 | 22 | `c_traj`, wrong (truth `c_root_master.x`) | 0/4 | 4/4 | 4/4 | 0/8 | **5** (was 0); 13 with mirror |
| `biped_heavy` | 21/21 | 1 | 22/22 | 22 | wrong, same | 0/4 | 4/4 | 4/4 | 0/8 | 5 (13) |
| `body_male_realistic` | 21/21 | 1 | 22/22 | 22 | wrong, same | 0/4 | 4/4 | 4/4 | 0/8 | 5 (13) |
| `body_female_stylized` | 21/21 | 1 | 22/22 | 22 | wrong, same | 0/4 | 4/4 | 4/4 | 0/8 | 5 (13) |

How it was measured: `code/rescore.py`, which calls the frozen `score.py` unchanged with my truth table
(`truth/review_arp__biped_light.json`). Bone names are identical on the four files. The per-file posing scan was done
on `biped_light` only.

## Findings, by importance

### 1. Truth table: rebuilt independently, primaries agree; 37 of the tester's extra entries fail

**What I did.** Dumped the rig (`out/dump_biped_light.*`). I chose each joint bone from the rest heads: the weighted
deform segment whose head is the joint (`out/info_biped_light.json`). Then I posed every visible, unhidden control
(all `Main` and `Secondary` bones, including deform-flagged ones) against every joint (`code/rv_scan.py`):
- 2 steps (0.1 and 0.4 rad), both signs;
- 4 states: IK default, FK, FK with `head_free=0` and `auto_stretch=1`, and IK with the same two changes.

**The key difference from the tester's check.** My "nothing upstream" test uses the **anatomical** ancestors: the
deform segments of every joint above. ARP's deform bones are flat: `arm_stretch`, `forearm_stretch`, `hand`,
`thigh_stretch`, `leg_stretch`, `root`, `spine_01`, `spine_02` and `head` have no deform parent. On those bones, the
deform-parent test in `verify_truth.py` (scan and verify modes) has nothing to check, so it always passes.

**Result** (`out/compare_tables_biped_light.txt`):
- **Same in both tables:** all 21 primaries; the IK primaries `c_hand_ik`, `c_toes_ik`; the body (`c_root_master.x`);
  the IK ends and poles; the `uarm`/`thigh` IK rejects (`c_arm_ik`, `c_thigh_ik`; they turn the bone 0.08 times the
  angle).
- **37 tester entries fail my check** (36 `partial` and 1 `valid`). Each is a parent that carries the joint. Examples:
  - `c_neck.x` is listed as valid for the head. It turns `neck.x` 1.0 times the angle as well.
  - `c_root_master.x`, `c_traj` and `c_pos` are listed for `spine1`, `spine2`, `head` and `shin`.
  - `c_arm_fk` and `c_spine_02.x` are listed for the forearm and hand.
  - `c_thigh_fk` is listed for the shin and foot.
  - `c_shoulder` is listed for the upper arm.

  In my scan, every one of them turns an anatomical ancestor by 1.0 times the angle. These are the 39 "scan-added"
  controls. The scan made the lists agree with whatever moves.
- **Missing from the tester's table** (deform-flagged bones were left out of its scan):
  - `c_thigh_b.l/.r` (collection `Secondary`) turns the thigh 1:1 on X, Y and Z in FK, and on Y only in IK. It is a valid
    second FK control of the thigh.
  - `c_arm_twist_offset.*` turns the upper arm on Y (twist) only, so it is partial.
- **Foot, IK route.** The tester has `c_foot_ik.*` as primary. In my check it fails the upstream clause at the larger
  steps on X, and on Y and Z at every step (the shin turns up to 1.02 times the angle). The control's pivot is not the
  ankle, so the leg solves again. By the TRUTH_GUIDE definition it is the IK end, not the foot's own control. Both
  readings are defensible.

**Effect on scores: none.** The measurer's best control equals the primary on every joint, so the strict, valid and
any-route columns are the same under both tables. The lists do matter as data: under the tester's table, a measurer
that named `c_neck.x` for the head or `c_root_master.x` for `spine1` would be scored "valid". **The `valid`/`partial`
columns of every ARP table in `engines/arp/truth/` cannot be trusted** until they are re-posed with an anatomical
check.

**On the perfect score.** It is not an artefact of the table. The primaries come from ARP's control naming (the
`c_*_fk` and `c_*` bones in `Main`), and my own posing confirms each one. ARP has exactly one visible control per
joint with gain 1, and the measurer ranks it first. Rigify (shared spine controls) and CloudRig have harder structures,
so the perfect score is a property of this engine, not of the method.

### 2. Body control: the measurer flips the elbow and knee pins (cause refuted, fault confirmed)

**What the tester said.** `c_root_master.x` scores 0.41 at state 0 and 0.78 at state 1 "because the IK hands and feet
are world-space targets". State 0 is right. State 1 is not explained by that: in state 1 the limbs are in FK.

**What happens in state 1.** The measurer flips all 13 switches at once. That includes `c_stretch_arm.*[elbow_pin]`
and `c_stretch_leg.*[leg_pin]`, which set a COPY_LOCATION to `c_stretch_*_pin`, a child of `c_pos`. A posing probe
(`logs/facts_bl.log`) shows the effect: in FK with `elbow_pin=1`, moving `c_root_master.x` 0.05 m moves the spine and
the wrist 0.050 m, but the elbow 0.000 m.

**The test: change only the pins.** I removed the 4 pin drivers in memory (`code/rv_run.py --drop-drivers`) and ran
the frozen measurer:

| File | `c_root_master.x` coverage, state 0 / 1 | Measured body |
|---|---|---|
| biped | 0.413 / 1.0 | `c_root_master.x` |
| dog | 0.552 / 1.0 | `c_root_master.x` |
| bird | union 1.0 | `c_root_master.x` |

In each case `c_root_master.x` ranks ahead of `c_traj` because it drags fewer bones (227 against 265 on the biped).
The tester's own runs gave `c_traj` (`results/nopin_*.json`).

**Which control is right.** For a solver, the body control is the one that moves the torso and leaves the feet planted.
That is `c_root_master.x`, the counterpart of Rigify's `torso`. The measurer's own comment states that intent ("a world
root drags every control and IK target"). `c_traj` moves everything, including the IK targets: it is the
trajectory/world control, the counterpart of Rigify's `root`. **The truth table is right; this miss is a measurer
fault**, caused by flipping all switches at once. The same defect family is already known for switch states. On the
parts without a torso the measurer always names a control; that is the known measurer property.

### 3. IK ends 0 of 27: cause confirmed for the legs; the arms have a second cause

**The code.** The IK-end rule walks the deform-parent chain and needs at least 2 rotating ancestors. In the result, the
parent index is -1 for `hand.*`, `forearm_stretch.*`, `leg_stretch.*` and `thigh_stretch.*`. `foot.*` hangs on
`c_thigh_b.*`, which does not rotate under IK. Confirmed from the code and the data.

**The test: change only the chain.** I re-ran the frozen `analyse()` offline on the saved responses (`code/offline_geo.py`)
with geometric parents, where a bone's parent is the deform bone whose tail is at its head. IK ends found:

| File | Before | With geometric parents |
|---|---|---|
| human legs (each human file) | 0/2 | 2/2 |
| `leg_single` | 0/1 | 1/1 |
| `leg_digitigrade` | 0/1 | 1/1 |
| `hand_realistic` | 0/1 | 1/1 |
| dog | 0/4 | 4/4 |
| bird legs | 0/2 | 2/2 |

That is 13 of 19 against 0 of 19.

**Human arms: still 0/2.** At rest the arm is nearly straight and stretch is off:
- A nudge across the arm swings the whole chain one way. Both segments turn the same way (projections −0.02 to −0.045),
  so the "opposite senses" rule rejects it.
- A nudge along the arm bends the chain the right way, but the hand follows only 0.07 of it, because the arm cannot
  reach further (`code/hand_ik_probe.py`).

This second cause is new. The bird wings fail for the same reason (2/4).

### 4. Mirror pairs 0 of 8: cause found

The frozen `_mirror` uses state-0 responses only. At state 0 (IK) the seven FK limb controls move nothing (n = 0), so
they cannot be paired.

The 8th pair, `c_shoulder.l/.r`, has a perfect response match (Jaccard 1.0). It is skipped because its head lies
0.02 m from the symmetry plane, inside the "on the axis" tolerance (0.0358 m = 2 % of height; `code/mirror_probe.py`).

The IK controls are paired (30 pairs in all). The Mixamo symptom is likely the same first cause (FK inert at the
default state). I did not check that.

### 5. Dog IK end checks that stay failed: a fault of the check

The ARP dog legs are three-bone IK: `thigh_b_ik03` has an IK constraint with chain 3, and `c_thigh_b` rotates. I moved
`c_foot_ik.l` 0.01 m (`logs/trans_dog_*.log`):
- `c_thigh_b.l`: head stays (0.00 times the step) and the bone turns 0.03 to 0.05 rad;
- `thigh_twist.l`: head moves 0.33 to 0.78 times the step;
- `foot.l`: follows 1.00.

The front legs behave the same way. So the IK end works. The truth check took `thigh_twist` as the chain root; the root
is `c_thigh_b`.

Side finding: the front leg is non-linear at this rest pose. On −Z the `thigh_twist_dupli_001` head moves 5.2 times a
0.01 m step, so a small step can flip the solution.

### 6. Post-run checks

- **Rig chosen:** `ARP RIG ...` on all ten files.
- **Rig unchanged:** `True` on all ten tester runs and on all of mine.
- **Dependency cycles:** 0 `Dependency cycle` lines in any log.
- **Repeat runs:** I made them on `biped_light` (2), `quad_dog` (1) and `leg_single` (1). Each is bit-identical to the
  tester's run: maximum difference 0.0, identical responses, FK answers, body ranking, IK candidates and mirror pairs.
  Timing: `biped_light` 6.0 s and 5.0 s; `quad_dog` 27.3 s (the tester's run: 37.4 s).

### 7. Wrong switch state (earlier defect 1): reproduced, not 0 cases

On `biped_light`, 12 of the 21 real joints have their best control reported at state 1 (all 13 switches flipped):
- `root.x`, `shoulder.l`;
- `forearm_stretch`, `hand`, `leg_stretch`, `foot` and `toes_01`, on both sides.

A single limb switch would do for all of these, and state 0 would do for `root.x` and `shoulder.l`. The tester counted
0 because the limb's own switch has the right value in state 1. By the RUN_PLAN definition the defect is present.

### 8. Body against template

The four human files give identical answers. They share the same rig (338 bones), and the mesh changes only which
finger bones carry weights: `biped_light` has 63 weighted deform bones, the others 69 (`c_index3`, `c_pinky2`,
`c_pinky3` unweighted on light). That changes the evaluation count (3203 against 3131), not any answer. So the score
depends on the template, not on the body, for these four.

## Corrected engine facts (posed on `biped_light`: `logs/facts_bl.log`, `facts2_bl.log`, `scan_bl.log`)

**IK/FK switch.**
- The property is `ik_fk_switch` on `c_hand_ik.*` and `c_foot_ik.*`. 0 = IK, 1 = FK, default 0 on the human. Values
  between blend: at 0.5, `c_forearm_fk` moves the wrist 0.012 m (0.046 m at 1), and `c_hand_ik` moves it 0.037 m
  (0.050 m at 0).
- All 194 drivers on the rig have `is_simple_expression` true, so they evaluate with scripts off.
- **Correction:** the constraint influences that change the limb use `var` and `(var_ikfk)`. `1-var` drives only the
  custom-shape display scale, the pole `Child Of_global` and the head `Child Of_traj`; it is not part of the IK/FK
  blend.

**Stretch.**
- `auto_stretch` is 0 by default. Pulling the IK hand 0.10 m away from the shoulder: arm length 0.535 m → 0.536 m. With
  1: 0.635 m.
- `stretch_length` scales the segments in both modes. In FK the shoulder–wrist distance goes 0.535 → 0.803 m. In IK
  the segments grow but the wrist stays on the target and the elbow bends.

**Spine.** One control per joint with gain 1, as the tester says: `c_root.x`, `c_spine_01.x`, `c_spine_02.x`,
`c_neck.x`, `c_head.x`. There are only two spine bones, so `spine3` is virtual.

**Root and body.** `c_pos` > `c_traj` > `c_root_master.x` > (`c_root.x`, `c_spine_01.x`). The body for a solver is
`c_root_master.x`. `c_traj` and `c_pos` move everything, including the IK targets (CHILD_OF `c_traj`).

**Head follow (corrected).** `c_head.x[head_free]` defaults to 1, and **1 = the head follows the neck**: `c_neck.x`
0.2 rad turns the head 0.200 rad, with `Child Of` influence 1. **0 = the head follows `c_traj`**: the head turns
0.000 rad. The tester's "1 = free" has the values the wrong way round.

**Poles.** `c_arms_pole.*` and `c_leg_pole.*` are always on.
- `pole_parent` defaults to 1, and 1 = the pole follows the IK foot or hand. Moving `c_foot_ik.l` 0.1 m moves the pole
  0.100 m; with 0 it moves 0.000 m.
- The driver path is malformed (`pose.bones["c_leg_pole.l"].["pole_parent"]`) but it still evaluates. The measurer's
  switch finder cannot parse it, which is one reason it found only 9 of 25 "other" switches.
- The pole angle is driven by the Y rotation of `c_arm_ik`/`c_thigh_ik`. 0.2 rad of that turns the bone 0.017 and
  0.015 rad.

**Pins and twist.**
- `elbow_pin` and `leg_pin` (default 0) pin the mid joint to `c_stretch_*_pin`, a child of `c_pos`.
- `c_shoulder.*[arm_twist]` and `c_thigh_b.*[thigh_twist]` set 0.5 → the upper arm or thigh twists 0.500 rad.

**Fingers.** `c_hand_fk.*[fingers_grasp]` and `c_<digit>1_base.*[bend_all]` curl digits 2 and 3 (0.5 → 0.5 and 1.0 rad
cumulative), not digit 1.

**Extra thigh control.** `c_thigh_b.*` (Secondary, deform-flagged, unweighted) is a second FK control of the thigh.

**Dog legs.** Three-bone IK: the chain root is `c_thigh_b`, not `thigh_twist`.

## What an animator would correct by hand (biped, the measurer's proposal used as is)

1. Body control: `c_traj` → `c_root_master.x` (1).
2. IK end controls not named: `c_hand_ik.l`, `c_hand_ik.r`, `c_foot_ik.l`, `c_foot_ik.r` (4).
3. Limb mirror pairs, if the description uses them: `c_shoulder`, `c_arm_fk`, `c_forearm_fk`, `c_hand_fk`,
   `c_thigh_fk`, `c_leg_fk`, `c_foot_fk`, `c_toes_fk` (8). These could also come from the `.l/.r` names.

**Total: 5 per human file, or 13 with mirror pairs.** The 21 joint controls, the 4 poles and the 4 IK/FK switches need
no correction.

The reported switch states are over-flipped (finding 7). A description that stores "state 1" for the FK controls would
also turn on `elbow_pin`, `leg_pin` and `auto_stretch`, and set `head_free` to 0, if used literally. Not counted above.

## The tester's proposals

1. **Build the IK chain from the moved set or from constraint targets, not from deform parents.** Tried as geometric
   parents (`code/offline_geo.py`; the rule was written before running it, but it was evaluated on these same files).
   - **Helps ARP:** IK ends 0 → 13 of 19.
   - **No effect on Rigify:** identical results on Rigify `biped_light`, `leg_single` and `quad_dog`.
   - **Use it for the IK chain only.** Applied to the whole deform tree, it breaks FK picks: `hips` → `c_traj`,
     `clav` → `c_spine_02.x`, and 17 to 19 of the bird's feather/wing joints.
   - **It adds false IK ends:** the mid-joint pins (`c_stretch_*`, `c_stretch_*_pin`), `c_foot_roll_cursor`, and the dog
     helpers `thigh_b_ik02/03`.
   - **It does not fix the near-straight arms.** That needs the "opposite senses" test changed, or a bent probe pose.
2. **Body (my proposal, not tried as code).** Score body coverage per IK/FK-only state, or never flip pin or parent
   properties together with IK/FK. Evidence: dropping the 4 pin drivers fixes the body on biped, dog and bird. It could
   hurt a rig whose body control is only "whole" in a state that needs a non-IK/FK switch. Not tested on other engines.
3. **Exclude hidden deform helpers** (the dog's `spine_03.x`). This would help ARP. It could hurt rigs whose real
   controls sit in collections hidden by default. Not tested.

## What I could not check

- Truth tables for `leg_single`, `leg_digitigrade`, `hand_realistic`, `head_stylized`, `wing_bird` and `quad_dog`. I
  did not re-table them. The bird 43/43, dog 25/26, hand 18/19 and head 3/5 are unproven by this review. Their
  `valid`/`partial` lists have the same deform-parent weakness.
- I did not scan `biped_heavy`, `body_male_realistic` or `body_female_stylized` by posing. They were rescored with the
  `biped_light` table; the bone names and rig are identical.
- The IK-only variant of the geometric chain (FK left unchanged) was not run as one function. The ends listed above come
  from the full variant, whose ik_candidates do not depend on the FK part.
- The Mixamo mirror symptom. The ARP add-on's Python (snap, UI). Interactive behaviour.

Housekeeping note: my first offline import wrote a Python byte-code cache file into the tester's
`code/frozen/__pycache__/` (`measure_frozen.cpython-311.pyc`). I deleted that one file. The frozen `.py` hashes are
unchanged, and `offline.py` now turns byte-code writing off.

## Files (under `engines/arp/review/`)

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)

- `REVIEW.md` (this file).
- `truth/review_arp__biped_light.json`: my truth table.
- `code/`:
  - wrappers and probes: `rb.sh`, `rv_dump.py`, `rv_info.py`, `rv_props.py`, `rv_scan.py`, `rv_trans.py`, `rv_facts.py`,
    `rv_facts2.py`, `rv_run.py`;
  - frozen copy: `frozen_copy/measure_frozen.py`;
  - analysis: `ana_dump.py`, `ana_scan.py`, `ana_loc.py`, `q_scan.py`, `mk_joints_human.py`, `mk_truth_review.py`,
    `compare_tables.py`, `rescore.py`, `cmp_runs.py`, `show_res.py`, `offline.py`, `offline_geo.py`, `mirror_probe.py`,
    `hand_ik_probe.py`.
- `out/`: dumps, `scan_biped_light.json` and summary, `compare_tables_biped_light.txt`, `geo/` (offline variant results).
- `results/`:
  - repeat runs `rv1_*`, `rv2_*`;
  - no-pin runs `nopin_*`;
  - rescoring `rescore_*.json`.
- `logs/`: all run logs.
