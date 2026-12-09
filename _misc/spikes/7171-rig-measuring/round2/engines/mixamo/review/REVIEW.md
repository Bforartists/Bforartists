# Review: the measurer on the `mixamo` rigs

Independent review of `engines\mixamo\` (ENGINE_REPORT.md, truth, results). All checks were rerun with my own scripts in `review\code\`.
Build `5.4.0 Alpha daac4b00d943`, background mode, factory startup, scripts off, a fresh user-resources folder per run. No file saved,
frozen hashes checked before and after (all five equal to `SHA256.txt`).

## Verdict

- **Holds:** rig unchanged on all five runs; right armature (`MX RIG ...`) every time; no dependency cycles; a repeat run of the frozen
  measurer by my own wrapper gives bit-identical response arrays (max difference 0.0) on `biped_light` and `body_female_stylized`.
  IK/FK switches 4 of 4, poles 4 of 4, arm IK ends 0 of 2 on the three bipeds and 2 of 2 on the two bodies, truth control in the qualifying
  list 22 of 22, the clavicle and foot misses and their causes, **4 hand corrections per file**, identical joint scores on all five files.
- **Changes:**
  - **Strict 17 becomes 18 of 22 on all five files.** The tester's hips entry (`Ctrl_Hips_Free`) fails the posing definition on
    `body_male_realistic` (its pivot is 0.092 of the height from the hips head, limit 0.08; it passes twist only), and the tester's own
    verify file shows that (`axes_ok: "Y"`). `Ctrl_Hips`, which the measurer names, passes all axes with pivot 0 on every file. I made
    `Ctrl_Hips` primary everywhere and `Ctrl_Hips_Free` valid where it passes (4 files). On the 4 files a strict 17 under the tester's
    convention is also defensible: two valid answers.
  - **Body control right on 5 of 5** (tester: wrong on 5). `Ctrl_Hips` is the analogue of Rigify's `torso`, the convention of the
    verified Rigify table (`torso` primary, world `root` in `also`). The tester admits two valid answers; the guide's worked example settles it.
  - **Valid (lenient) 18 becomes 20**: `Foot_FK_<S>` passes the posing check (it is the hidden MCH child the foot copies). It is still a
    hand correction (hidden bone), so the correction count does not change.
  - **"The table did not carry from the bipeds to the bodies" is wrong as stated.** The foot IK control bends the thigh on the bipeds too
    (on Y by 0.54, on Z by 1.01 of the step). The draft only "held" on the bipeds because the check accepts one passing axis, and X passes
    there by a geometric coincidence. With one consistent acceptance rule the table is the same on all five files.
- **Causes:** mirror 0 of 8 found (two measurer rules, confirmed); arm IK end "nearly straight arm" partly confirmed, the deciding factor is
  the nudge direction; foot-IK mechanism confirmed (knee pole hangs on the foot control), its body-specific framing refuted.
- **Unproven:** whether proposal P1/P2 hold on unseen rigs (tuned here); whether a two-sided IK-end nudge adds false ends elsewhere.

## Corrected score table (frozen measurer results of the tester, rescored with my tables `review\truth\`)

| File | Strict | Valid | Any route | In qualifying list | IK ends | Poles | IK/FK switches | Body | Hand corrections | Mirror limb pairs |
|---|---|---|---|---|---|---|---|---|---|---|
| `biped_light` | 18 (tester 17) | 20 (18) | 20 (18) | 22 | 2/4 | 4/4 | 4/4 | right (tester: wrong) | 4 | 0/8 |
| `biped_heavy` | 18 (17) | 20 (18) | 20 (18) | 22 | 2/4 | 4/4 | 4/4 | right | 4 | 0/8 |
| `biped_tail` | 18 (17) | 20 (18) | 20 (18) | 22 | 2/4 | 4/4 | 4/4 | right | 4 | 0/8 |
| `body_male_realistic` | 18 (17) | 20 (18) | 20 (18) | 22 | 4/4 | 4/4 | 4/4 | right | 4 | 0/8 |
| `body_female_stylized` | 18 (17) | 20 (18) | 20 (18) | 22 | 4/4 | 4/4 | 4/4 | right | 4 | 0/8 |

22 joints, none shares a bone, truth `null` only in the IK route (upper arm, forearm, thigh, shin). Remaining strict misses: both
clavicles (`Ctrl_Spine2` measured) and both feet (`Foot_FK_<S>` measured). Scored with `review\code\score_review.py` (copy of the
tester's `score_master.py` that reads the frozen scorer read-only and writes to `review\out\scoreR_*`).

## Findings, by importance

### 1. Truth tables: written blind, then compared (biped_light)
My table was written from my own rig dump (`out\rdump_biped_light.json`) and my own posing sweep (`code\rv_sweep.py`): every non-deform
pose bone, every free rotation axis, steps 0.1, 0.2, 0.4 rad, both signs, in four switch states (all IK, all FK, arms FK + legs IK,
arms IK + legs FK). A control passes an axis only if it passes at all six step/sign combinations (ratio 0.8 to 1.25, pivot at most 0.08 H,
deform ancestors below 0.1 of the step). Translations 0.02 H per local axis for body, IK ends and poles.

Comparison with the tester's table, entry by entry (`code\cmp_truth.py`): **0 disagreements on the 28 primary claims** as first written.
Differences in the side lists: `Foot_FK_<S>` valid (mine; it passes, tester did not test MCH bones); `FootHeelMid_<S>` partial for the IK
foot (mine); `Ctrl_Foot_01_<S>` partial for the IK thigh (tester; passes at 2 of 6 step/sign combinations only); body control
(`Ctrl_Hips` mine, `Ctrl_Master` tester); clavicle IK route (mine repeats `Ctrl_Shoulder`, tester none; no score effect). Each reject
entry in either table fails in my sweep. Heavy and tail give pass lists identical to light (0 differences).

After the sweeps of the two bodies I changed my own hips entry (see verdict): `Ctrl_Hips_Free` pivots at the waist, 0.070 H (light),
0.072 H (female), 0.092 H (male) from the hips head. On the male body only `Ctrl_Hips` (and the hidden `Hips_Free_Helper`) pass all
axes. The tester's verify accepted `Ctrl_Hips_Free` there with axes_ok "Y" (twist), because the shared check passes a claim on one axis.
Same weakness for the IK foot on the bipeds (axes_ok "X"). **A claim should need its two bend axes, not one axis.**

### 2. Mirror pairs 0 of 8: cause found, two rules of the frozen measurer (confirmed)
Offline re-analysis of the saved responses with a copy of `_mirror` (`code\mirror_variant.py`, not the frozen file):
- The finder uses **state 0 responses only**. The file default is IK, where all 14 FK limb controls move nothing, so they are never paired.
  Using all states: 7 of 8 truth limb pairs recognised (biped_light, biped_heavy, body_male_realistic).
- The clavicle controls are **skipped as midline controls**: their heads are 20 mm from the midline, inside the tolerance of 2 % of the
  height (36 mm on biped_light). Center tolerance 0.25 of that plus all states: 8 of 8 on all three files.
Frozen setting reproduces 17 pairs and 0 of 8 exactly. The scorer's "measured pairs" also needs both sides strict-right, so even with the fix
the clavicle and foot pairs stay unscored until those misses are fixed. The state-0 rule likely explains Rigify's 0 of 8 as well (not checked there).

### 3. Arm IK end "nearly straight arm": partly confirmed, the deciding factor is the nudge direction
Test (`code\run_bent.py`): move the IK hand controls toward the shoulder in memory so the elbow bends by B degrees, run the frozen
`collect` + `analyse` (arm IK controls and poles only), and nudge each local axis both ways with the measurer's IK-end rule.

| File, bend | Frozen measurer arm ends | +Y nudge (away from shoulder): end follows | -Y nudge (toward shoulder) | X, Z nudges |
|---|---|---|---|---|
| biped_light 6.3 (rest) | 0/2 | 0.04 | rule met | same-sense swing, rule fails |
| biped_light 10 / 15 / 17.3 / 20 | 0/2 | 0.11 / 0.24 / 0.32 / 0.43 | rule met | fail |
| biped_light 30 / 45 | **2/2** | 0.96 / 1.00 | rule met | fail |
| body_male_realistic 17.3 (rest) | 2/2 (via +Z) | 0.38 | rule met | +Z meets the rule |
| body_male_realistic straightened to 6.3 | **0/2** | 0.20 | rule met | -Z meets it, +Z does not |

So bending the arm makes the end appear and straightening it makes it disappear: the bend matters. But the same 17.3 degrees gives 0/2 on
the biped and 2/2 on the male body, and the nudge toward the shoulder meets the rule at every bend on both files. The cause: the frozen
measurer nudges only the + direction of each local axis (it tries - only when + moves nothing at all), and on the T-pose bipeds no + axis of
`Ctrl_Hand_IK` shortens the shoulder-to-hand distance (+Y points down the forearm, away from the shoulder; a non-stretching chain cannot follow).
Legs are found at any bend (5.5 and 2.0 degrees tested) because `Ctrl_Foot_IK` +Z points up, toward the hip.

### 4. Foot IK control and the bodies (mechanism confirmed, body-specific claim refuted)
Test (`code\foot_ik_test.py`), IK state, `Ctrl_Foot_IK_<S>` rotated 0.1/0.2/0.4 rad both signs, thigh angle as a fraction of the step:

| File | X axis to leg bend-plane normal | thigh turn X / Y / Z | after muting the knee pole's Child Of |
|---|---|---|---|
| biped_light | 0.0 deg | 0.00 / 0.54 / 1.01 | 0 / 0 / 0, all axes pass |
| body_male_realistic | 30.4 deg | 0.36 / 0.60 / 1.07 | 0 / 0 / 0 |
| body_female_stylized | 18.0 deg | 0.32 / 0.60 / 1.04 | 0 / 0 / 0 |

Muting the Child Of did not move the rest pose (0 m, 0 rad). The knee pole `Ctrl_LegPole_IK_<S>` hangs on the foot control by Child Of,
so turning the foot swings the knee. On the T-pose bipeds the X axis is exactly the bend-plane normal, so X alone keeps the pole in the plane.
This is the same engine behaviour on every body; the T-pose biped is the special case.

### 5. Clavicle and foot misses: causes confirmed by changing the rule
Offline re-analysis of the saved data with a copy of `analyse` (`code\measure_variant_r1.py`, sha256 d4699db0...147199, replaces nothing):
- P1 (a rotator fails a bone when it turns the bone's deform parent by more than 0.1 of the step): both clavicles right on all five files.
- P2 (prefer a visible control with a custom shape before comparing moved-bone counts): both feet right on all five files.
- P1 + P2: strict 22 of 22 on all five files. **Tuned on these files: not a result for them.**

### 6. Post-run checks
Unchanged True and hash parts changed [] in all six tester runs and both of my reruns. Armature chosen: `MX RIG <subject>` (bound mesh).
No "cycle" line in any tester or review log. Tracked deform bones 24 of 25 (light, tail), 54/60/63 of 65 (heavy, male, female): the untracked
ones are leaf end bones with no vertex weights (`HeadTop_End`; finger `*4` bones; on the female body `Toe_End`), asymmetric on the male body
(right finger tips only). Tail and light differ by 8 evaluations: the MCH IK roots `Arm_IK_<S>` near the straight-arm singularity flip their
adaptive sign between the two files; no effect on any score.

## Engine facts (checked by posing; tester's facts hold except where noted)
- IK/FK: pose-bone property `ik_fk_switch` on `Ctrl_Hand_IK_<S>` and `Ctrl_Foot_IK_<S>`, 0 = IK (default), 1 = FK. Works with scripts off
  (100 SCRIPTED drivers, expressions `var` / `1-var`). In IK every FK control turns no deform bone; in FK every IK control turns none
  (sweep, all four states). Per limb, independent (mixed states behave as expected).
- Stretch: none. IK constraints `use_stretch` False, chain 2, 500 iterations, `ik_stretch` 0 on every bone; the hand does not follow a pull
  past reach (0.04 of the nudge at rest).
- Spine: one control per joint, ratio 1.0, pivot 0: `Ctrl_Spine`, `Ctrl_Spine1`, `Ctrl_Spine2`, `Ctrl_Neck`, `Ctrl_Head`.
- Hips and body: `Ctrl_Hips` turns the pelvis about its own head and carries everything above (in FK all 25 deform bones; in IK the
  IK hands and feet stay). `Ctrl_Hips_Free` turns pelvis and legs about the waist (top of the hips bone), not about the hips joint (new detail).
  `Ctrl_Master` is the world root, carries all.
- Clavicle: `Ctrl_Shoulder_<S>`. In FK the arm does not follow its rotation (`Ctrl_Arm_FK` is a child of `Ctrl_Spine2` and copies only the
  shoulder's location); in IK the arm root follows and the arm re-solves to the fixed hand target.
- Poles: always on in IK. Arm poles Child Of `Ctrl_Hips`, **leg poles Child Of the foot IK control, so rotating the foot swivels the knee**
  (the important correction: this is why the foot IK control is not an own control of the foot by the definition, on every file).
- IK ends: `Ctrl_Hand_IK_<S>` (also sets the hand rotation), `Ctrl_Foot_IK_<S>` (root of the foot-roll stack; the actual IK target is
  the MCH `Foot_IK_target_<S>`). Both Child Of `Ctrl_Master`. No parent or follow switches: `ik_fk_switch` is the only custom property.

## Body against template
The joint score does not depend on the body (18/20/20/22 on all five). What changes with the body, and why:
- Arm IK ends: hand-control axis orientation relative to the shoulder-hand line plus the elbow bend (finding 3), not body detail.
- Hips entry in the table: the waist pivot of `Ctrl_Hips_Free` sits at 0.070 to 0.092 of the height from the hips head, around the 0.08 limit.
- Foot IK entry: leg plane angle against the foot control's X axis (finding 4); a table difference only under one-axis acceptance.
- Tracked deform count and false-pole count: weights of leaf bones and the arm-end result above.

## What an animator would correct by hand (biped_light, measurer output as it is)
Joints: **4** (unchanged from the tester): `clav_L`, `clav_R` (measured `Ctrl_Spine2`, which turns the chest) and `foot_L`, `foot_R`
(measured hidden MCH `Foot_FK_<S>`). The hips answer `Ctrl_Hips` is the designed, visible main hips control: no correction.
Beyond the joints (not in the pass-mark count, listed for the rig description): 2 arm IK ends missing on the T-pose bipeds (and
`Ctrl_Hand_IK_<S>` listed as a pole), 12 false IK ends (foot-roll helpers, `Foot_IK_target_<S>`, `ToeEnd_<S>`), 3 to 6 false poles, and
no limb mirror pairs. Body control: right.

## The tester's proposals
| Proposal | Here (tuned on these files) | Other engines' `biped_light` (saved data, their testers' tables, not reviewed by me) |
|---|---|---|
| P1 ancestor rule | clavicles fixed: strict +2 on all five | Rigify 21 -> 21 (qualifying 21 -> 22), ARP 22 -> 22, CloudRig 15 -> 15, Rig Creator 12 -> 12: no harm seen |
| P2 visible control before helper | feet fixed: strict +2 on all five | no change on Rigify, ARP, CloudRig, Rig Creator |
| P3 drop the opposite-sense test | arm ends 4/4 on all files, no new false ends here | **hurts**: Rigify strict 21 -> 19 and false IK ends 6 -> 13; CloudRig false ends 11 -> 39; Rig Creator 1 -> 7 |
Better than P3: nudge both directions of each axis in the IK-end test (my own nudge test meets the rule with -Y at every bend on both
arm files). Needs a new collect, not run with the measurer; its effect on other engines is unknown.

## Not checked
- Fingers, toe and head ends; the add-on's own Python (never run).
- `body_female_realistic`, `body_male_stylized` (not measured by the tester).
- A two-sided IK-end nudge inside the measurer; the mirror fix on other engines; other engines' truth tables (used only for the harm check).
- Whether the arm-end bend threshold (20 to 30 degrees on biped_light) holds at other nudge sizes (only 0.01 H used).
- Interactive behaviour.

## Files (all in `engines/mixamo/review/`)

(Only the files named in `FINDINGS_ROUND2.md`, section Files, are in this record. Scripts, logs, dumps and measurer response arrays listed below were not published.)
- `REVIEW.md` (this file); `truth\mixamo__<subject>.json` (my five tables)
- `code\`: `rdump.py`, `show.py` (rig dump); `rv_sweep.py`, `rv_analyse.py`, `rv_loc.py` (posing sweep); `make_review_truth.py`, `cmp_truth.py`;
  `score_review.py` (scorer copy); `mirror_variant.py`; `run_bent.py`; `foot_ik_test.py`; `measure_variant_r1.py`, `reanalyse.py` (proposal
  variants, offline); `run_master_review.py` (repeat run); `peek_result.py`; `bl.sh`
- `out\`: sweeps and pass lists, `bent_arms_*.json`, `bent_legs_biped_light.json`, `footik_*.json`, `scoreR_*.json`, `var\`, `xeng\`, `rerun\`
- `logs\`
