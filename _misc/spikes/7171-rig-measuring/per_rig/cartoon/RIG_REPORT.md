# Cartoon character (`cartoon_character.blend`): per-rig investigation, spike 7171

Work folder: `D:\bfa_spikes_work\7171-measure\per_rig\cartoon\`. Build `bfa_build_windows_Release_x64_vc17_Release` (Blender 5.4 alpha hash eee8ff2b189a), headless, one instance at a time, fresh `BLENDER_USER_RESOURCES` on D:. Nothing written on C:. The library file was opened only, never saved. Items I did not run are marked **not checked**.

## 0. Short answer

1. Reproduced exactly. Frozen A strict 5/22, v2 21/22. The raw response arrays are bit-identical to the first agent's (`code/cmp_repro.py`).
2. Truth audit: **no wrong truth found.** For every joint the truth control is a shaped, selectable bone (visible in the default state for the 10 non-limb joints, in a hidden FK layer for the 12 limb joints), and every measured pick that differs is a hidden helper or a deform bone itself (frozen), or `torso` for the head (v2). Caveat: for the 12 arm and leg joints the truth is the **FK** control. It is dead and hidden in the file as shipped (IK is on), and the file's own animations do not key it.
3. "Up to 109 controls pass" is wrong as stated. It is 109 list **entries** (control x switch state). The real number is 13 distinct controls for a foot, median 6 for all joints. The list is long because every one of the 14 switch states repeats the same control.
4. The separating signal I found is plain rig data, not measurement: **is the control something an animator is shown?** = it has a custom shape OR it is in a visible bone collection and not hidden. Put first in the ranking it gives cartoon 21/22, **no joint lost on any of the 9 rigs, the wooden doll stays at 17** (v2's shape-first rule drops it to 6). But it changes the outcome on this rig only; on 4 of the 9 rigs it is constant by construction (section 4).
5. Zero IK controls found has one cause: the deform tree is flat (the deform bones hang under non-deform ORG bones). Building the chain from rest geometry finds all 4 IK ends and 4 poles, and then all four `ikfk_switch` props classify as IK/FK (section 5). That same fix hurts Rain if it also feeds the FK ranking, so it must be kept separate (section 5.2).
6. As is, neither version can pose this rig in FK without hand work: frozen needs **21** corrections, v2 needs **5** (section 6).

## 1. Reproduction (frozen v1 and v2)

Commands: `bf.sh frozenX code/run_measure.py cartoon measure_frozen reFx --extra=results/extra_cartoon.json`, same for `measure_v2` -> `reV2x`. Logs `logs/frozenX.*`, `logs/v2X.*`. Scoring with a copy of `score.py` (only the results path changed): `python code/score.py reFx cartoon`.

| item | first report | my rerun | source |
|---|---|---|---|
| A strict, frozen | 5/22 | **5/22** | `results/score_reFx_cartoon.json` |
| A, truth in list (capped at 12) | 20 | 20 | same |
| A, truth in list, uncapped | 22 | **22** (`exp.run` with `list_cap` 100000) | `results/rule_scores.txt` |
| B strict / in list, frozen | 4 / 18 | 4 / 18 | `score_reFx_cartoon.json` |
| A strict, v2 | 21/22 | **21/22** (only miss: `head`) | `results/score_reV2x_cartoon.json` |
| A in list v2 / B v2 | 22 / 19 (B in list 20) | 22 / 19 (20) | same |
| body control | `torso` right | `torso` right, both versions (`root` second) | `results/reFx_cartoon.json` -> `analysis.body_ranking` |
| switch sources | 14 found, 4 `ikfk_switch`, 0 classed IK/FK | 14, 4, **0 classed** | `meta.switches`, `code/switch_report.py reFx cartoon` |
| IK controls | 0 | 0 (`analysis.ik_candidates` empty) | `reFx_cartoon.json` |
| mirror pairs, truth pairs found | frozen 0-1 of 8 (see note), v2 7 of 8 | frozen: 1 of 8 truth pairs, 0 of 8 by measured picks; v2 7 of 8 | `score.py` output |
| cost | 6921 evals, 10.7 s | 6921 evals, 10.4 s | `logs/frozenX.out.txt` |

Differences found:
- Run **without** the extra-bone list I tracked 120 deform bones instead of 121 (the missing one is a guess.py bone, `LOOK-spine`, only used for B). A and all responses were identical. With `--extra` the arrays are bit-identical to `results/heldF_cartoon_resp.npz` (max abs diff 0.0, `code/cmp_repro.py`). The v2 npz in the shared folder does not exist (v2 reuses the frozen collection).
- TABLES.md column "mirror pairs (truth pairs found / 8)" shows "1/8 (0)" for frozen. In `score.py` the first number is truth pairs recognised (1) and the bracket is pairs formed from the measured picks (0). Consistent, just easy to misread.
- **"109 controls pass" is a count of (control, state) entries.** Distinct controls: foot 13, toe 15, median 6, max 15 (`results/audit_lists.json`, printed in my session; table in section 3). The 16 states (default, all-flipped, 14 per-switch) repeat the same control up to 14 times.

## 2. Why the true control is not the first one (frozen)

The frozen order is `ik, carry, pivot, dof, mixed, nmoved, nall, shape, ...`. `nmoved` ascending means "move the fewest deform bones". On this rig the control chain is `real control -> MCH helper (child of it, hidden, no shape) -> ORG -> DEF`. The helper rotates the same joint 1:1 and moves *fewer* bones than the real control, because the helper sits below the point where the real control hands the rest of the body on (live: rotating `hips` moves 76 deform bones, `MCH-hips.flex` 29, `code/audit_live.py`). The deform bones themselves (`DEF-*`) pass trivially: rotate a bone, that bone turns; they move 1 or 2 bones, so they win every limb joint. Of 126 candidate controls that are deform bones, none is an animator control here (truth controls with the deform flag: 0 of 21; on Mixamo 22 of 22, MrBHead 21 of 21, doll 20 of 21, `code/attr_survey.py`). So "deform" cannot be used as a blanket demotion (tested: all-rig 134, worse).

The 14 states come from the switch flips. State 1 flips all 14 influence-changing props at once (also `pivot_slide`, `neck_follow`, `isolate`...), so it is not a clean "FK mode".

## 3. Truth audit (all 22 joints)

Method: `code/dump_rig.py` (bone collections, hide, hide_select, custom shape, locks, constraints, actions) -> `results/live_dump.json`; `code/audit_live.py` rotates truth and measured control by 0.30 rad in every open axis, in the default state and in FK mode (the four `ikfk_switch` set to 0), and reads the deform bone and the count of deform bones that move -> `results/audit_live.json`. Table text: `results/audit_table.txt`. Pose was restored after each nudge; nothing saved.

Layers (bone collections) in the file: visible 1, 2, 3, 5, 6, 8, 10, 12, 14, 15, 16, 29. Hidden: 7, 9, 11, 13, 25 (FK arm / FK leg controls) and 30, 31, 32 (DEF, MCH, ORG: 77 + 110 + 63 bones). Actions `Pose` and `Idle` key 76 and 57 bones; none is a hidden-layer helper.

| joint | truth control | frozen pick | v2 pick | what the live test shows | verdict |
|---|---|---|---|---|---|
| hips | `hips` (L1, shape, visible, keyed, loc locked) | `MCH-hips.flex` (L31, no shape, never keyed) | `hips` | both turn DEF-hips 0.30; truth moves 76 deform bones, helper 29 (legs not carried) | **truth right**; frozen pick works only as a helper |
| spine1 | `spine` | `MCH-spine.flex` | `spine` | same 47 bones, same angle | truth right (equivalent mechanics, helper hidden) |
| spine2 | `ribs` | `MCH-ribs.flex` | `ribs` | 47 vs 45 bones; head shift 20 mm vs 0 | truth right |
| spine3 | none (same bone as spine2) | `MCH-ribs.flex` | `ribs` | no bone of its own | truth right (a free point, as in the first report) |
| neck | `neck` | `MCH-neck` | `neck` | 33 vs 33 bones | truth right (helper hidden) |
| head | `head` | `MCH-head.001` | `torso` | head: 33 bones, shift 13 mm. torso: 76 bones, **head shifts 141 mm** | truth right; **v2 wrong** (the `torso` yaw channel passes the 1% pivot test at 16 mm, the real `head` has pivot 41.6 mm and loses on that flag) |
| clav L / R | `shoulder.L/R` (L1, shape, keyed) | `DEF-shoulder.L/R` (L30, hidden) | `shoulder.L/R` | DEF bone moves 1 bone, truth 5 (L, default) / 30 (R) / 30 FK | truth right |
| uarm L / R | `upper_arm.L/R` (L7 / L9, hidden, shape, not keyed) | same | same | angle 0.00 in default, **0.30 in FK mode**, moves 29 bones | truth right **for FK**; dead by default |
| farm L / R | `forearm.L/R` (L7 / L9) | `DEF-forearm.*.01` | `forearm.*` | DEF: 1 bone, live always. truth: 0.00 default, 0.30 in FK mode, 27 bones | truth right for FK |
| hand L / R | `hand.L/R` | `DEF-hand.*` | `hand.*` | same pattern (26 bones in FK mode) | truth right for FK |
| thigh L / R | `thigh.L/R` (L11 / L13) | same | same | 0.00 default, 0.30 FK, 6 bones | truth right for FK |
| shin L / R | `shin.L/R` | `DEF-shin.*.01` | `shin.*` | 4 bones FK mode; 0 default | truth right for FK |
| foot L / R | `foot.L/R` | `DEF-foot.*` | `foot.*` | 3 bones FK mode; 0 default. `foot_ik` also passes (6 bones, default) | truth right for FK; **both valid** with `foot_ik` for IK posing |
| toe L / R | `toe.L/R` (L11+12, visible, shape, keyed) | `DEF-toe.*` | `toe.*` | live in both modes | truth right |

Counts: truth right 22 of 22 (spine3 vacuous). Measurement right (as an animator control) 0 of the 17 frozen misses: 5 are hidden unshaped MCH helpers (hips, spine1, spine2, neck, head), 12 are DEF bones. The one v2 miss is `torso` for the head. Truth wrong 0. "Both valid" only for foot/hand IK controls (`foot_ik`, `hand_ik`), which are an IK answer, not the FK joint control.
What an animator sees (`results/live_dump.json`, default state): hips, spine, ribs, neck, head, shoulders, toes, the four IK controls, `torso`, `root`. They do not see forearm.L, hand.L, thigh.L, shin.L, foot.L (and R) unless they turn FK on (the file's `rig_ui.py` toggles the layers; scripts are disabled in a headless run, so the layer toggling itself is **not checked**). Only 9 of the 21 truth controls are keyed in the file's own actions (hips, spine, ribs, neck, head, shoulder x2, toe x2); the arms and legs of both actions are keyed on `hand_ik.*` / `foot_ik.*` (`results/audit_table.txt` last lines).
Other audit notes:
- `upper_arm` and `thigh`: the Y (twist) channel does not turn the tracked first segment bone (`DEF-upper_arm.L.01`): passes on [X, Z] only (`results/truth_ctrl_pivots.txt`). Twist goes to the `.02` segment. The truth bone choice (`.01`) is defensible; twist is therefore not described.
- Shoulder asymmetry in the default state: rotating `shoulder.L` moves 5 deform bones (hand held by IK), `shoulder.R` moves 30 (hand and fingers follow). Same switches, symmetric constraints. Cause **not checked**.
- hips, ribs, head have a pivot offset (hips X/Z about 50 mm live, ribs 66 mm, head 42 mm in the measurement); ratio is 1.00 everywhere.

## 4. The separating signal and the offline test

Why helpers pass: the test "turns the joint 1:1 about its own head within 8% of body height" accepts everything above the joint in the chain (parents, mechanism bones, helper copies). Foot: `DEF-foot`, `MCH-foot`, 4 roll/rocker bones, `MCH-foot_ik_target`, `foot_ik`, `foot_roll`, `foot`, `thigh`, `root`. Of the 13, the animator-facing ones are `foot`, `foot_ik`, `foot_roll`, `thigh`, `root`; the other 8 are hidden helpers without shape.

Rule R (name-free, uses rig data): a candidate is **presented** if `custom_shape` is set, or it is in an enabled bone collection and `hide` is false. Rank presented controls before non-presented ones, then the frozen order unchanged. Implementation: key `present` in `code/measure_x.py` (copy of v2 analysis with extra features; only the analysis, the collection step is untouched). Offline run on the saved responses of all nine rigs: `code/exp.py`, output `results/rule_scores.txt`.

A strict, every rig (22 joints each; "!" = body control wrong in that rig, unchanged by the rule):

| order | sky | rigify | mixamo | **cartoon** | jack | jill | mrb | **doll** | rain | dev 3 | held 6 | all 9 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V0 frozen | 21 | 18 | 22 | 5 | 20 | 18 | 18 | 17 | 14 | 61 | 92 | 153 |
| V2 shape first (shipped v2) | 21 | 18 | 22 | 21 | 20 | 18 | 18 | **6** | 14 | 61 | 97 | 158 |
| **R present first** | 21 | 18 | 22 | **21** | 20 | 18 | 18 | **17** | 14 | 61 | 108 | **169** |
| R2 present first, shape before nmoved | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 18 | 14 | 61 | 109 | 170 |

Joint-level change against V0 (`results/rule_scores.txt`): V2: cartoon +16, doll +1 -12. R: cartoon +16, every other rig +0 -0. R2: cartoon +16, doll +1.
Truth control in the (uncapped) list: unchanged by R (it only reorders): 22/22 cartoon.

Honest limits of R:
- It is a no-op on 5 rigs. "Presented" is constant over all candidates on rigify, mixamo, jack, jill and the doll (every candidate is shaped or visible). It matters on cartoon (130 of 380 candidates presented), sky, MrBHead, Rain. Of those only cartoon changes in score. So one rig supports it and the 8 others only show it does no harm. I developed it on this rig; it is **not held out**.
- Both halves are needed. Shape alone fails the doll (V2: 6). Visibility alone fails the Body Mechanics rigs and cartoon: order `vis` first gives cartoon 9, Jack 8, Jill 6 (all 9 rigs 133) because their true FK controls are in hidden collections.
- Every truth control on the 9 rigs is "presented" (checked with `code/attr_survey.py` against `controls`), so the rule never demotes the truth in this data. A rig whose animator control is hidden and has no widget would lose.
- R2 comes from scanning orderings on the same data and gains one doll joint: treat as tuning, not evidence.
- I tested other signals that failed: demote deform-flagged controls (134), put "bone is its own deform bone" last (101), prefer larger `nall` (125 / 140), prefer control without constraints (165 / 169 only with R).
- Head stays wrong in cartoon with R. The cause is the `pivot` flag (1% of height) putting `torso` (16 mm) before `head` (42 mm). Reordering to `dof` before `pivot` loses another joint (cartoon 20, all 168). Not fixed.

## 5. Rest of the rig

### 5.1 Body control
`torso` is first in both versions (right). `root` is also a valid whole-body mover: both carry 100% of the deform bones over the two states (torso only 42% in the default state because the IK hands and feet stay planted, 100% when flipped). `torso` wins because it drags fewer rig bones (277 vs 382 `n_all`). `torso` has loc unlocked (L1, shape). Verdict: truth right, `root` valid as an alternative. Source `reFx_cartoon.json` `body_ranking`.

### 5.2 IK controls: why zero, and what finds them
Cause (found): the deform tree in the measurer follows armature parents. All limb DEF bones have an ORG parent (non-deform), so each is a root of the deform tree (`parent: None` for the fingers, hand, forearm segments, `code` output in my session; dump: `DEF-hand.L` parent `ORG-hand.L`). The IK finder walks `dparent` to build the chain, finds none, and skips. The `carries_children` test has the same blind spot.
Fix tested: parent = the deform bone whose rest TAIL is within 1% of height of this head (only where no deform ancestor exists; real armature roots stay roots) -> `geo_ik` in `code/measure_x.py`. Result on cartoon (`results/ik_geo_all_rigs.txt`): ik ends `hand_ik.L/R`, `foot_ik.L/R` found, poles `upper_arm_pole.L/R`, `thigh_pole.L/R` found. False positives: 10 hidden mechanism bones (`MCH-foot.*.roll/rocker`, `MCH-foot_ik_target`), which the "presented" rule removes.
Cost on other rigs: sky, Rigify, Mixamo, Jack, Jill, MrBHead, doll: ik list identical. Rain: ik ends 2 -> 50 (mostly face bones `ACT-`, `GRP-`; `IK-Foot.L` appears) and A drops 14 -> 12 because the IK list feeds the FK ranking (`ik` key). So: use the geometric chain **only to report IK controls**, keep the old chain for the ranking. With that, R scores are unchanged (169). I did not re-score all rigs with that exact decoupled build; the 167 / 151 numbers in `exp` output are for the coupled build. **Decoupled all-rig score: not checked.**
Also tried: using the geometric tree for everything (`geo_tree`): cartoon 5 -> 9 (V0), but with R cartoon 21 -> 18 and Rain 14 -> 11 (all 163). Rejected.

### 5.3 IK/FK switches
`code/switch_check.py` (-> `results/switch_check.json`) with the geometric IK list:
| property | owner | default | flip | what the data say |
|---|---|---|---|---|
| `ikfk_switch` | `hand_ik.L`, `hand_ik.R`, `foot_ik.L`, `foot_ik.R` | **1.0 = IK on** | 0.0 = FK | constraint influences of the IK copy constraints go 1 -> 0; IK controls (`hand_ik`, `foot_ik` and 5 foot mechanism bones) become dead; `upper_arm/forearm/hand` (arm) or `thigh/shin/foot` (leg) become live |
Polarity is read from which side has the live IK end (default). Classification as IK/FK-like: frozen 0 of 4 (reproduced), with the geometric IK list **4 of 4**, none of the 10 other switches is classed as IK/FK. Live check (`code/audit_ik_live.py`, `results/audit_ik_live.json`): translating `hand_ik.L` by 0.05 moves the hand 0.050 and 29 deform bones at value 1.0, nothing at value 0.0 (same for R, and the feet: 6 bones). Rotating FK controls: dead at default, live (0.30 rad on the joint) at 0.0 (`audit_live.json`). Every one of the 12 dead-at-default truth FK controls maps to exactly one switch, correctly: arm L -> `hand_ik.L.ikfk_switch`, leg L -> `foot_ik.L.ikfk_switch`, same for R (`results/control_requires_switch.txt`).
Other switches (`isolate` x6, `auto_rotate`, `bend_alpha`, `pivot_slide`, `neck_follow`, `inf_extent`): found, their meaning is not measured. `isolate` moves nothing at rest (influence flips 1 -> 0, no pose change). **Not checked:** whether `isolate` or `pivot_slide` matter during motion.

### 5.4 Couplings and ratios
Measured right: `DEF-neck` follows `head` at ratio 0.50 (also `neck` at 0.50); `DEF-spine` follows `ribs` 0.50 and `hips` 0.50 (rotation distributed along the spine). Every chosen FK control has ratio 1.00. Pivot offsets as in section 3. Segment-bone couplings (`DEF-forearm.L.02` follows `hand_ik` 0.99, shoulder 0.53 ...) appear in the coupled lists but are not used. Locks read correctly (hips loc locked, forearm and shin hinge `-LL`, shoulder Y locked). Not checked: that each coupling ratio holds for large angles.

### 5.5 Mirror pairs
v2: 7/8 truth pairs, 105 pairs; 96 are `.L/.R` name mirrors, 6 more are valid `_L/_R` pairs (ear, hair, eyelid) and 2 swap `rocker.01` with `rocker.02` of the other side (the two respond mirrored: right). Missed: `shoulder.L/R`. Cause: the pairing skips any control within 2% of height of the midline (`abs(x - x0) < tol`) and the shoulder heads sit at x = +-0.018 (tol 0.036). Test `center_frac = 0.25` (`code/measure_x.py`, `results/` printed in session):
| rig | sky | rigify | mixamo | cartoon | jack | jill | mrb | doll | rain |
|---|---|---|---|---|---|---|---|---|---|
| v2 truth pairs / 8 | 2 | 6 | 8 | 7 | 7 | 7 | 6 | 8 | 5 |
| centre 0.25 | 2 | 7 | 8 | **8** | 8 | 8 | 7 | 8 | 6 |
No rig loses. The pair count grows (Rain 259 -> 339, Rigify 71 -> 82); whether the extra pairs are right is **not checked** except on cartoon (105 -> 112, new pairs not itemised). The channel map between mirrored controls is still wrong in the first agent's note; I did not test it.

## 6. Would the solver work from this?

Frozen, as is: **no.** Corrections by hand: 17 controls (every joint except `uarm` x2 and `thigh` x2 and `spine3`; these 17 picks are hidden helpers or the deform bone itself) plus 4 switches (no IK/FK classification) = **21**. Even after the controls are fixed, the 12 limb controls are dead in the default state, which the description does not say.
v2, as is: 21 of 22 controls right. Corrections: `head` 1; the 4 `ikfk_switch` props must be named as IK/FK and set to FK before posing the arms and legs (12 controls are dead at default, v2 lists them under state 1 = all 14 switches flipped, which also moves `pivot_slide` and `neck_follow`) = 4; total **5**. If the user wants IK posing, 8 IK controls and 4 poles are missing as well (12 more).
With rule R + geometric IK reporting: 1 correction (`head`). The state per control (which one switch) is already in the data (section 5.3). Not tested end to end with a solver: **not checked**.

## 7. Weak spots in my own work
- Rule R was found on this rig and has measurable effect on one rig only. 8 other rigs agree only in that nothing breaks. No truly held-out rig.
- "Presented" reads `hide` and the collection visibility as shipped. In a file saved in FK mode, or by an author who hides IK, the visible side changes; the shape half protects cartoon, rigs with unshaped hidden FK would not be protected.
- Truth is itself an FK convention. For this file a different, equally valid task is "the controls the file's animators use" (IK on hands and feet): not tested.
- Decoupled IK report not re-scored on all nine rigs. Mirror change not checked for false pairs beyond cartoon.
- `n_qualifying` / uncapped lists come from my own re-analysis (`list_cap` 100000); the first agent's 22 uncapped matches.
- Shoulder L/R asymmetry, `isolate` and `rig_ui.py` layer behaviour not checked. The live audit used one 0.30 rad axis rotation per axis, in two switch settings; no combined poses.
- No second reviewer run of the offline scripts yet.

## Files
`code/` (copies of frozen and v2 measurers, `measure_x.py` with my extra ranking features and fixes, `exp.py` offline ranking harness, `audit_lists.py`, `audit_live.py`, `audit_ik_live.py`, `dump_rig.py`, `switch_check.py`, `attr_survey.py`, `cmp_repro.py`), `results/` (`reF*_cartoon*`, `reV2*_cartoon*`, `score_re*`, `live_dump.json`, `audit_*`, `rule_scores.txt`, `ik_geo_all_rigs.txt`, `switch_check.json`, `control_requires_switch.txt`, `truth_ctrl_pivots.txt`), `logs/`. `results/tmp*` and `t_*` files are scratch from the offline runs.
