# Rain v2: what measuring finds, what is wrong, what fixes it

Spike 7171, per-rig report for **Rain v2** (CloudRig family). Folder: `D:\bfa_spikes_work\7171-measure\per_rig\rain\`.
Build: `bfa_build_windows_Release_x64_vc17_Release` (Blender 5.4 alpha, hash eee8ff2b189a). File opened: `rain_v2.1.blend1` (read only, never saved).
Everything not marked with a file name below was run by me. Anything I did not run is marked **not checked**.
Paths in `[brackets]` are relative to this folder unless they start with `results\` (the shared first-agent folder, which I only read).

## 1. Short answer

- I reproduced the first agent's numbers exactly, offline (section 2).
- 8 joints are misses. Two of them (both thighs) are not real misses: the measured control is a second valid control. Three of them (spine1 to spine3) are a real measurement gap with a clear cause (section 3). Hips and both hands are real wrong picks.
- No-name ranking rule: **gate** (prefer a control that an IK/FK switch turns on and off over one that is always live, when the moved sets tie). On all nine rigs it never loses at the published v2 order. Rain 14 to 16.
- A second rule, **lever** (for bones that Stretch To aims at the next bone), fixes the three spine joints. It fires only on Rain, so the other eight rigs give no evidence about it. Rain 16 to 19.
- Hand and foot IK ends are missed because 174 of the 372 deform bones have no deform parent, so the chain walk finds no chain. A geometric chain (tail of one bone on head of the next) finds them, and then all five `ik_*` switches are classified IK/FK. It also fixes cartoon, which had 0 IK controls.
- Mirror pairing fails on ties between twin controls and on controls near the middle plane. Two small changes take the 8 truth pairs from 5 to 8 on Rain, and from 56 to 64 of 72 over all nine rigs, with no loss on any rig.
- Cost: 45 575 evaluations / 606 s fell to 22 465 / 337 s (about half) with an identical derived description, except that 14 one-sided channels on 6 face/helper controls are now reported as dead.
- The body control (truth MSTR-Pelvis) is still wrong (MSTR-Hips) and hips is still wrong. I found no name-free rule for either that holds on all nine rigs.
- Solver verdict: **not as is.** With the published description 11 things need a human; with my changes 2 (section 8).

## 2. Reproduction (task 1)

Method: `python code\score.py heldF rain` and `heldV2 rain` on the saved data (`results\heldF_rain.json`, `results\heldF_rain_resp.npz`, `results\guess_rain.json`). Copy of score.py writes only to `out\`. Output: [out\score_heldF_rain.json], [out\score_heldV2_rain.json].

| item | first report | my run | match |
|---|---|---|---|
| A strict, frozen (heldF) | 14 | 14 | yes |
| A strict, v2 (heldV2) | 14 | 14 | yes |
| true control in qualifying list (uncapped) | 19 | 19 | yes |
| B (guess.py bones plus measuring) | 14 | 14 | yes |
| guess.py alone | 13 | 13 | yes |
| body control | MSTR-Hips, truth MSTR-Pelvis, not top 3 | same | yes |
| mirror, frozen | 0 of 8 | 0 of 8 | yes |
| mirror, v2 | 4 of 8 (truth pairs recognised 5) | 4 of 8 (5) | yes |
| evaluations / seconds | 45 575 / 606 s | read from `meta.cost`: 45 575, 606.04 s, 12.73 ms each | yes |
| candidates / pose bones / weighted deform bones | 2204 / 2216 / 372 | same (`meta.candidate_stats`, `meta.n_deform_weighted`) | yes |
| IK controls | poles and spine ends found, hand and foot ends not | `analysis.ik_candidates` in `results\heldF_rain.json`: ik_end = IK-CTR-Spine2, IK-Spine3; 18 pole controls; no hand/foot ik_end | yes |
| transform-channel switches | two, detected only | `results\switches_heldF_rain.json`: ACT-Lips_Corner.L and .R, LOC_Z, "not measured per state" | yes |

I also reproduced the whole nine-rig table with my own offline copy (`code\rank.py`): frozen order 61 development / 92 held-out, published v2 order 61 / 97. Same as the first report.
Label note: the published v2 default order equals the row "V1 shape first" in `variants.py`; the row called "V2" there is a different order. I use "published v2 order" for the default of `measure_v2.analyse`.

## 3. Truth audit (task 2)

Live probes (headless, restored after each nudge): `code\probe_pose.py` (rotate or move one control in a chosen switch state, report deform-bone and mesh response), `code\probe_a.py`, `probe_b.py`, `probe_c.py`, `probe_d.py`, `probe_e.py`. Results in `out\pose_audit1.json` (text view `out\pose_audit1.txt`), `pose_audit2.json`, `pose_audit3.json`, `probe_a.json`, `probe_c.json`, `probe_d.json`, `probe_e.json`.
"Mesh moved" = fraction of evaluated vertices that move by more than 1 mm on the five body meshes (body, jeans, top, shoes, head).

State facts of the file as saved (`out\probe_c.json`, `probe_a.json`): all four limbs are in **IK** (`ik_arm_*` = 1, `ik_leg_*` = 1, polarity 1 = IK), the spine is in **FK** (`ik_spine` = 0). No action is assigned. Only Layer 1 and Layer 2 are visible. No bone is hidden or unselectable (`hide`, `hide_select` false everywhere I looked). So in the saved file the FK arm and leg controls are dead until the switch is flipped.

### 3.1 The eight misses

| joint | truth control | measured (frozen / v2) | verdict | evidence |
|---|---|---|---|---|
| hips | MSTR-Pelvis | DEF-Pelvis / STR-Spine1 | **truth right, measurement wrong** | Rotating MSTR-Pelvis rotates 322 deform bones (whole torso and arms; head keeps its orientation because `head_hinge`=1), jeans 90 %, top 99 % of vertices move. It is the parent of the FK spine. DEF-Pelvis moves only itself (jeans 23 %, top 34 %): it is a skin bone in a hidden collection. STR-Spine1 is a stretch helper. MSTR-Hips is a second valid answer for "pelvis only" (18 to 21 bones, thigh roots plus Spine1 at 0.69). MSTR-Pelvis is on a hidden layer; its twin MSTR-Pelvis_Parent (same response) is on Layer 1 and visible. |
| spine1 | FK-Spine | DEF-Spine1 / STR-Spine1 | **truth right**, test fails for a known reason | Section 3.2. |
| spine2 | FK-RibCage | DEF-Spine2 / STR-Spine1 | **truth right**, same reason | Section 3.2. |
| spine3 | FK-Chest | DEF-Spine3 / STR-Spine1 | **truth right**, same reason | Section 3.2. |
| hand_L, hand_R | FK-Hand.L/.R | DEF-Hand.L / STR-Forearm3.L (and .R) | **truth right; measurement valid only mechanically** | All of FK-Hand, IK-Hand, DEF-Hand, STR-Forearm3 turn the hand 1:1 and the same 23 bones follow (`out\pose_audit1.txt`, hand rows: ratio 1.00, 23 bones, body mesh 27 %). FK-Hand is dead in the saved IK state and live after `ik_arm_left`=0. DEF-Hand is a skin bone, STR-Forearm3.L is a hidden stretch helper that sits between FK-Hand (its parent) and DEF-Hand (its child). Neither is something an animator grabs. |
| thigh_L, thigh_R | FK-Thigh.L/.R | Root_Leg.L/.R (both orders) | **both valid** | In the FK state FK-Thigh, FK-Thigh_Parent and Root_Leg move the same 10 bones at 1:1 (`out\pose_audit1.txt`, S1 rows; same jeans 47 %, shoes 50 %). Root_Leg also turns the thigh about the bone's own axis (roll) at 1:1, FK-Thigh does not (0.11, the Stretch To bone ignores the roll). Root_Leg is live in the IK state too (one channel, 0.89). Root_Leg sits on a hidden layer ("IK-CTR - Secondary IK Controls"). FK-Thigh.L is hidden in the saved state; its twin FK-Thigh_Parent.L is visible. A solver can use either. |

### 3.2 The three joints where the true control does not pass (spine1 to spine3)

Cause: **Stretch To, not bendy bones.**

- The FK spine has 3 controls (heads at z = 0.911, 1.085, 1.207). The deform spine has 3 segments (z 0.821 to 1.013, 1.013 to 1.158, 1.158 to 1.291). Each FK control's head sits in the **middle** of a deform segment, not at its head.
- Each deform spine bone has a Stretch To constraint to the next stretch helper (probe_a: DEF-Spine1 Stretch To STR-Spine2, DEF-Spine2 to STR-Spine3, DEF-Spine3 to STR-Spine5). So it keeps its head and only aims.
- Rotating FK-Spine by 0.05 rad turns the target by about the lever share, so the bone turns only that share: predicted (target height minus pivot height) / (target minus bone head) = 0.531, 0.503, 0.632 for spine1, 2, 3. Measured (`results\heldF_rain_resp.npz`, x/z channels): 0.496 / 0.36, 0.481 / 0.505, 0.636 / 0.628. Same numbers in the live probe `out\probe_e.json`.
- Causality test (`out\probe_e.json`): set bbone_segments to 1 on the three bones, ratios identical (0.496 / 0.481 / 0.636). Mute the three Stretch To constraints, all ratios become 0. So the bendy segments do nothing to the pose matrix this measurer reads; Stretch To is the cause.
- Everything above the pivot turns 1:1: FK-Spine turns DEF-Spine2, Spine3, Neck and the clavicles at 1.0, so the rotation is real and usable, only attributed one joint low.
- Verdict: the truth table's assignment (FK-Spine for spine1, FK-RibCage for spine2, FK-Chest for spine3) is the position order and is right for an animator. The measurer cannot confirm it with the 1:1 test.

### 3.3 Sample of hits (live)

| joint | truth control | live result | verdict |
|---|---|---|---|
| neck | FK-Neck | Neck 1.00, head mesh 97 %, visible (Layer 2) | right |
| head | FK-Head | Head 1.00, head mesh 89 to 94 %, visible | right |
| clav_L, clav_R | MSTR-Clavicle | Clavicle 1.00 in every state, 7 to 9 bones, visible | right |
| uarm_L | FK-Upperarm.L | FK state: Upperarm 1.00 on x and z, 0.11 on roll (same Stretch To effect); 30 bones; saved state hidden, visible twin FK-Upperarm_Parent.L gives the same response | both valid (twin) |
| farm_L, farm_R | FK-Forearm | FK state: Forearm 1.00, 25 bones, visible; dead in IK state | right |
| shin_L, shin_R | FK-Shin | FK state: Shin 1.00, Foot, Toe 1.00, 8 bones, visible; dead in IK state | right |
| foot_L, foot_R | FK-Foot | FK state: Foot 1.00, Toe 1.00, shoes mesh 50 % | right |
| toe_L, toe_R | FK-Toe | Toe 1.00, shoes 8 to 38 %, live in both states | right (IK-Toe is a second valid control in the IK state) |

Not probed live: the R side of uarm, clav, head (same rig, left/right built the same; I only probed R for hand, thigh, forearm, shin, foot, toe). Fingers not probed.

### 3.4 Visibility does not separate controls from helpers on other rigs
In the saved file state, the picks that were wrong on Rain are all hidden (DEF-Pelvis, STR-Spine1, DEF-Hand, STR-Forearm3, Root_Leg), but the truth controls on the other rigs are visible only 0/22 (sky), 10/22 (both Body Mechanics), 9/21 (cartoon) of the time (`out` computed in the session, `code\rank.py` features `vis`). Putting visibility into the order drops held-out from 97 to 62 (first position) or 91 (late position). Not usable as a ranking key.

## 4. Separating signal and rule (task 3)

Offline on the saved response data of all nine rigs (`code\rank.py`, `final_rule.py`, `lever.py`; outputs `out\rule_scores.txt`, `out\final_rule_scores.txt`, `out\lever_candidates.txt`). A strict, truth as in `results\truth.py`. Rig order: mixamo, rigify, sky (development) then jack, jill, cartoon, doll, mrb, rain (held-out).

### 4.1 Rules tried and dropped
- Demote a control that is itself a weighted deform bone: Rain unchanged (14), sky 21 to 12, mrb 18 to 7, doll 6 to 2. Dropped. On three rigs the true control is a deform bone.
- Visibility first: see 3.4. Dropped.
- Geometric deform tree for the `carry` and `ik` features (Rain 14 to 11, cartoon 21 to 18). Dropped for ranking, kept for IK detection (section 6).
- Reordering the published features, local search over moves of one feature (`code\grid3.py`): no ordering raises Rain without a loss elsewhere beyond gate.

### 4.2 Rule 1: gate (no names)
Feature: a control is **gated** if it responds in exactly one of state 0 (file default) and state 1 (all switch properties flipped). An always-live control is not gated. Put `gate` into the published v2 order directly before `nall`:
`shape, ik, carry, pivot, dof, mixed, nmoved, gate, nall, depth, state, pivotv, ratio`, gated first.
Why it works: of two controls with the same moved set, the one a switch turns off is an FK or IK control, and the one that is always live is a mechanism, a skin bone or a stretch helper. It decides hand_L/R (FK-Hand over STR-Forearm3).
Data: it does **not** fix the thighs (Root_Leg wins earlier on `mixed`: 3 passing channels against 2), nor hips.

### 4.3 Rule 2: lever fallback (no names)
For a deform bone b, for each control rotation channel that turns b by a ratio r of at least 0.15, take the control's head. Let f = share of b's length that lies beyond the control's head along b's axis (0.15 < f < 0.85), and the control's head within 0.25 of the bone length of the axis. If |r minus f| < 0.12, the control is a **lever candidate** for b. Use it only when the best ordinary candidate is `mixed` or has a pivot above 1 % of height; among lever candidates take lowest state, then visible, then custom shape, then fewest dragged bones.
Why: it is exactly the Stretch To lever effect (3.2).
Fires on: Rain spine1, spine2, spine3 only. On the other eight rigs it produces no candidate for any of the 22 joints (`out\lever_candidates.txt`), so those rigs neither support nor contradict it. I found the rule on Rain, so it is not held out. Rain's three picks are FK-Spine, FK-RibCage, FK-Chest, the truth.

### 4.4 Scores, every rig (A strict out of 22, [out\final_rule_scores.txt], [out\rule_scores.txt])

| rule | mixamo | rigify | sky | jack | jill | cartoon | doll | mrb | rain | dev | held-out | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen order (V0) | 22 | 18 | 21 | 20 | 18 | 5 | 17 | 18 | 14 | 61 | 92 | 153 |
| published v2 order | 22 | 18 | 21 | 20 | 18 | 21 | 6 | 18 | 14 | 61 | 97 | 158 |
| + gate | 22 | 18 | 21 | 20 | 18 | 21 | 6 | 18 | **16** | 61 | 99 | 160 |
| + gate + lever | 22 | 18 | 21 | 20 | 18 | 21 | 6 | 18 | **19** | 61 | **102** | **163** |

Gains over published v2: Rain +5 (gate +2, lever +3). Losses: none on any rig.
Robustness of gate over the six orders of `variants.py` (`out\rule_scores.txt`): published order and four others +0 to +2 per rig; on the two orders where `shape` is late (frozen order and "no dof, shape late") sky loses 3. So gate is safe at the published order, not at every order. Per-rig deltas of the six orders are in that file.

### 4.5 What stays wrong on Rain (3 joints after the rules)
hips (STR-Spine1 instead of MSTR-Pelvis) and both thighs (the valid twin Root_Leg). Why hips cannot be fixed by a name-free rule I tried: the moved sets of the candidates are nested (1, 22, 324, 372 bones: STR-Spine1 / MSTR-Hips / MSTR-Pelvis / ROOT). The truth is the third level. The existing "carries its children" test would pick it, but the deform tree of Rain is nearly flat (174 of 372 deform bones have no deform parent, DEF-Pelvis has no deform child), so `carry` is true for everything and the smallest set wins. A geometric tree (tail on head) did not help ranking (4.1). Not solved.

### 4.6 Confidence flag (extra)
A pick is flagged low confidence if it is `mixed`, has pivot above 1 % of height, or does not carry its children (`code\conf.py`, `out\confidence_flag.txt`, counts over the joints with a truth bone; 195 of 198 joints): of 157 right picks 16 are flagged, of 38 wrong picks 31 are flagged. On Rain: 3 of 6 wrong picks flagged. The solver can ask a human for flagged joints. (Computed on the gate order, without lever.)

## 5. The rest of the rig (task 4)

### 5.1 Body control
Measured MSTR-Hips, truth MSTR-Pelvis (rank 10 of 971 in `analysis.body_ranking` uncapped, `code\lab.py` view).
Live check (`out\pose_audit1.txt`, translation rows): moving ROOT moves all 372 deform bones; moving MSTR-Pelvis (or its twin MSTR-Pelvis_Parent) moves 304 rigidly in the default state (feet stay planted in IK) and all 372 in the FK-limb state; moving MSTR-Hips moves only 22 (pelvis, thigh roots).
So the right body control is **MSTR-Pelvis (torso master), twin MSTR-Pelvis_Parent visible**; ROOT is the world root. MSTR-Hips is wrong for "moves the whole body" in the file's own state.
Why the rule picks it: it uses the largest rigid share over *all* switch states and then the fewest dragged rig bones. MSTR-Hips reaches 0.995 in state 1 only (spine switched to IK, where it becomes the base of the IK spine), with 888 dragged bones against 1652 for MSTR-Pelvis. In the default state it moves 0.5 % (`per_state` {0: 0.005, 1: 0.995}).
Why a simple filter fails: requiring a minimum share in state 0 (`code\bodytest.py`, thresholds 0 to 0.3) fixes nothing net. With 0.1 the pick becomes FK-Chest_Child (0.77 in state 0), because 372 deform bones are mostly face and fingers: the upper body alone already holds 77 % of them, so "at least 90 % of the best" cannot tell chest from pelvis. Thresholds 0 to 0.15 keep 6 of 9 rigs right (sky and doll are wrong too), 0.3 gives 4. **Not solved.**

### 5.2 Why the hand and foot IK ends are not found
The IK-end test walks up the **deform** tree from the moved end bone. In Rain 174 of 372 deform bones have no deform parent (DEF bones hang on STR bones, which are not deform). DEF-Hand.L, DEF-Foot.L, DEF-Forearm1.L, DEF-Shin1.L, DEF-Pelvis all have none. The walk starts with an empty chain and rejects the control. The saved data show the controls do what an IK end does: IK-Hand.L translated 1.6 cm moves DEF-Hand.L at 1.00 and the forearm bone at 1.22 with a rotation (`out\pose_audit1`).
Fix tested (`code\measure_v3.py`, option `geo_tree`): a deform bone with no deform ancestor takes as parent the deform bone whose tail lies within 1 % of height of its head. Result on Rain with end ratio at least 0.9: IK-Hand.L/.R, IK-Hand_Parent.L/.R, IK-P-Hand_Parent.L/.R, IK-Foot.L/.R, MSTR-Foot.L/.R, MSTR-Foot_Parent.L/.R, MSTR-P-Foot_Parent.L/.R, IK-TGT_Stretchy_Foot.L/.R: all four limb ends found with their parent twins. False positives (listed): ROLL-Foot_RollBack.L/.R, ROLL-Toe.L/.R, FK-Foot.L/.R (state 1, end = toe), STR-Head, MSTR-Head_Lower, P-BB-Nose_4.M. Face ends at ratios 0.5 to 0.8 are removed by the 0.9 filter. Over all nine rigs the IK list changes only on cartoon (0 to foot_ik.L/R and hand_ik.L/R plus MCH-foot targets and rockers) and Rain; the other seven lists are identical (`out` session check). The spine IK ends (ratio 1.5) are still found without the filter.

### 5.3 Switches
Properties read by influence drivers (the only kind the first agent follows), from `meta.switches`, default and alternative values, polarity, effect (state 1 = all flipped):

| property (on bone Properties_IKFK unless noted) | default | other | meaning, polarity | effect, measured |
|---|---|---|---|---|
| ik_spine | 0 | 1 | 1 = IK spine, 0 = FK spine (default FK) | FK-Spine and FK-RibCage die; IK-CTR-Spine1/2, IK-Spine1/2, MSTR-Chest and its parent come alive |
| ik_arm_left, ik_arm_right | 1 | 0 | 1 = IK arm, 0 = FK arm (default IK) | FK-Upperarm, FK-Forearm, FK-Hand, FK-Upperarm_Parent, HNG-Upperarm_Parent come alive; IK-Hand, IK-Forearm, IK-Hand_Loc, IK-Hand_Parent, IK-P-Hand_Parent die |
| ik_leg_left, ik_leg_right | 1 | 0 | 1 = IK leg, 0 = FK leg (default IK) | FK-Thigh, FK-Shin, FK-Foot, FK-Thigh_Parent, HNG-Thigh come alive; 12 to 13 IK/foot-roll controls die |
| ik_stretch_arms / _legs / _spine | 1 | 0 | 1 = stretch on | no control changes live status (legs: IK-Leg_Stretch.R dies) |
| sticky_eyesockets (Properties_Face) | 0 | 1 | 1 = eye sockets follow | 32 face constraint influences |
| sticky_eyelids (Properties_Face) | 0.1 | 1 | amount 0 to 1 | 28 face constraint influences |

First-report classification: only ik_spine was recognised as IK/FK; my recompute without the geometric chain finds none (my filter end ratio at least 0.9 removes the spine ends at 0.59 to 0.67 in that variant, so I report the first report's "1 of 5" as the published number). With the geometric chain all five (ik_spine, ik_arm_left/right, ik_leg_left/right) are classified IK/FK and the stretch and sticky properties correctly are not (`out` session check, same code as `switch_report.py`).

**Missed entirely: 18 properties that drive Armature-constraint target weights.** The finder follows only `constraints[].influence` drivers. In this rig 76 of 519 drivers write `constraints[].targets[].weight` (`out\probe_c.json`, `driver_kinds`). Properties read only that way: head_hinge (1.0 default), neck_hinge (0), fk_hinge_arm_left/right and fk_hinge_leg_left/right (0), ik_parents_arm_left/right and ik_parents_leg_left/right (0, enumeration 0..), grab_parent_left/right (1), ik_pole_follow_hands (0) and _feet (1), eye_target_parents (0), teeth_follow_mouth (0). Effect I saw: with head_hinge = 1 the head does not follow the chest in orientation (DEF-Head rotation ratio 0.00 under every spine and pelvis rotation, `out\pose_audit1.txt`): a solver that assumes FK inheritance will get the head wrong. ik_fingers_left/right have 0 drivers (consumed some other way): **not checked**.

**The two transform-channel "switches"** (`results\switches_heldF_rain.json`): ACT-Lips_Corner.L and .R, location Z. They are not switches. Each is a face slider: 23 ACTION constraints (`Action_Lips_Corner_Up+Wide`, on lip, cheek and laugh-line helper bones) have influence = `wide * 20`, where `wide` is the control's local Z (`out\probe_d.json`). The control has Limit Location Z from -0.015 to 0.05. Measured influence at Z = -0.015, 0, 0.02, 0.05: 0, 0, 0.40, 1.00 (both sides). Default 0 (off). Polarity: more +Z, more smile/wide. Deformation at full: 40 deform bones move up to 4.9 cm; at Z = -0.015 only the control's own motion (42 bones, 1.2 cm) because the influence clamps at 0. The controls also have SCALE_Z drivers on Armature weights (10 each). Not relevant for body FK.

### 5.4 Couplings
`analysis.fk[*].coupled` for Rain (offline printout in this session): hips lists FK-Spine at 0.28; uarm lists IK-Forearm at 0.49; thigh lists IK-Shin at 0.27; foot lists IK-Foot at 0.67; thigh_R also ROLL-Foot.R at 1.17. These are chain-geometry effects of the IK bones, not design couplings. The real design couplings of this rig are not reported as couplings: the spine lever 0.5/0.5/0.63 (spine1 to 3 have an empty `coupled` list because the children do not follow rigidly, the test needs `rigid_frac` at least 0.5), and head_hinge (a ratio of 0 for the head). The lever fix (4.3) and the weight-driver switches (5.3) are where these belong.

### 5.5 Mirror pairs
Frozen 0 of 8 (only controls live in state 0 were paired; the FK limb controls are dead there). v2 4 of 8 (truth pairs 5 recognised). Reproduced with my copy of the v2 pairing (`code\mirror2.py`, option `tiebreak=False`): 5 of 8 truth pairs.
Two reasons for the other three (clav, hand, toe):
1. Ties. Many controls have the same mirrored response and the same position (twins: MSTR-Clavicle, STR-Clavicle, DEF-Clavicle). The greedy loop takes the first of equal distance. Fix: among partners with equal distance (rounded to 0.1 mm) prefer the one whose structural signature matches: deform flag, custom shape, rotation mode, locks, parent depth, number of constraints, connected flag. No names.
2. A control within 2 % of the height of the mirror plane is skipped as "central". Rain's clavicle heads sit at x = ±0.023. Fix: do not skip; but a partner must not be on the same side (|dx| at least a quarter of the tolerance).
Result (`out\mirror_scores.txt`, truth pairs out of 8): 

| rig | published v2 | + tie-break | + near-axis |
|---|---|---|---|
| mixamo | 8 | 8 | 8 |
| rigify | 6 | 6 | 7 |
| sky | 2 | 2 | 2 |
| jack | 7 | 7 | 8 |
| jill | 7 | 7 | 8 |
| cartoon | 7 | 7 | 8 |
| doll | 8 | 8 | 8 |
| mrb | 6 | 6 | 7 |
| rain | 5 | 7 | **8** |
| total | 56 | 58 | **64** of 72 |

My copy of the published rule reproduces the first report's per-rig counts (8, 6, 2, 7, 7, 7, 8, 6, 5). Pair counts rise (rain 259 to 338). Precision check using names only for the audit: name-mirror-consistent pairs on Rain 229 of 259 before, 329 of 338 after. Other rigs have names that do not follow `.L/.R` (mixamo, doll, mrb), so this check says nothing there. The per-channel map (which axis flips sign) is not looked at; the first report says it is wrong.

## 6. Cost (task 5)

Where the time goes (`results\heldF_rain.json`, `out\cost_offline_checks.txt`, `out\probe_time.json`):
- 45 575 evaluations x 12.7 ms = 580 s of 606 s. One evaluation (view-layer update after one nudge) is 12.6 ms with the meshes hidden, 19.5 ms with meshes visible, 14.6 ms with meshes visible but modifiers off (`out\probe_time.json`). The measurer already hides the meshes. Reading the matrices back is 0.13 ms. Depsgraph update instead of view-layer update: the same (13.0 ms).
- Records: 28 092 (state 0: 13 001, state 1: 13 001, 10 per-switch states: 209 each). 17 413 records did not move any deform bone, and every such channel is nudged a second time with the opposite sign: 17 413 extra evaluations (38 %). Only 14 of those retries ever found a response (`sign` = -1).
- Of 2204 candidate controls, 1024 ever move a deform bone, 1180 never do. 994 move in state 0, 973 in state 1; 30 are live only in state 1.

Tests:
1. **No sign retry + state-1 pass restricted** (`code\measure_v3.py` options `--no-retry --prune1`, run `code\run_measure_rain.py`, raw `out\cost_nr_p1_rain.json`, `_resp.npz`). In the state-1 pass only measure controls that were live in state 0, plus every bone that feeds a switched constraint (its parent chain and its constraint and pole targets, recursively), plus the descendants of the bones carrying switched constraints. 1250 of 2204 controls remain.
   - Evaluations 22 465 against 45 575 (49 %). Seconds 337 against 606 (56 %); per evaluation 14.3 ms in this run (other agents were running, so wall time is only indicative).
   - State of the rig unchanged: hash equal before and after (`meta.unchanged` true, no part changed).
   - Derived description compared with the first run, re-analysed with the same code (`code\cost_cmp.py`, `out\cost_compare.txt`): best control per deform bone identical (0 of 372 differ), qualifying lists identical (0 differ), IK list identical, body ranking identical, mirror pairs identical. **Different:** the channel-liveness report for 6 controls (DEF-COR-HLP-Thumb1.L, DEF-COR-HLP-Thumb2.L, GRP-Jaw_Upper, P-ACT-Lips_Corner.L/.R, GRP-STR-Nose_Front): their 14 one-sided channels now read as dead. None is a body joint. On rigs with a limit that allows only one direction of a body joint this retry matters; I did not test those rigs live (**not checked**).
2. Offline soundness of the restricted state-1 list before running it: using only parent chains the candidate set missed 7 of 30 controls that wake in state 1 (the IK spine controls, which are constraint targets); adding constraint targets closes this (the live run's best/qualifying lists are identical). Soundness proven only for Rain.
3. **Skip controls that are hidden** (`out\cost_offline_checks.txt` and a session check): 989 of the 1024 live controls are in hidden collections in the saved file, and 5 of the 22 truth controls (MSTR-Pelvis, FK-Upperarm L/R, FK-Thigh L/R) are hidden. Unsafe; not run.
4. **Meshes and modifiers disabled**: meshes already hidden by the measurer; that is the 12.6 vs 19.5 ms difference above. Nothing further to gain from modifiers.
5. **Measure one side and mirror**: 626 controls have their head left of the mid plane, 619 right, 959 central. It would save up to about 28 % of evaluations but mirror pairing needs the responses; **not run**.
6. **Prune channels with no dependency on any deform bone using the depsgraph**: **not run** (no Python access to the dependency relations; 1180 never-live controls exist, so the ceiling is 53 % of channels, about 8 000 of the saved evaluations in state 0 and 1 each).
Estimated lower bound if the two ideas that I did not run were also used: not estimated.

## 7. Solver question (task 6)

Question: could the solver pose the rig in FK from the measured description as is?

**No.** With the published (v2) description, a person has to fix 11 things:
1. hips: wrong (STR-Spine1): 1
2. spine1, spine2, spine3: wrong or missing: 3
3. hand L, hand R: a hidden stretch helper or skin bone instead of FK-Hand: 2
4. body control: MSTR-Hips instead of MSTR-Pelvis: 1
5. the four limb IK/FK switches (arm L/R, leg L/R) are listed as "swaps live controls, no IK control involved", so the solver is not told that value 0 means FK: 4

Not counted but still needed or risky: the head follows nothing when `head_hinge` = 1 (switch not found); thighs use Root_Leg (valid in the FK state). To pose in FK the solver also has to set the four limb properties to 0 before using FK controls.
IK or mirrored posing would add: 4 IK end controls not found (hands, feet), 4 truth mirror pairs not recognised (v2), plus the 18 unseen weight-driver properties.

With my changes (gate, lever, geometric chain for IK ends and switch classification, mirror tie-break) the remaining human corrections are **2**: hips (MSTR-Pelvis) and the body control (MSTR-Pelvis). The two thighs still differ from the truth but work.

## 8. Weak spots in my own work

- The rules were designed on Rain's misses. Gate was tuned with Rain only but checked on all rigs; lever fires only on Rain, so it has no test elsewhere. The Rain result 19 of 22 is a development number, not a held-out number. Gate loses 3 on sky in two of the six orders tested.
- "Truth right / both valid / measurement right" is my judgement from live responses and from layer visibility in the saved file. For twins (MSTR-Pelvis and its _Parent, FK-X and FK-X_Parent) I could not decide which one an animator would grab; I said both valid. I did not open the rig UI (scripts disabled), so what the add-on shows is **not checked**.
- Live probes covered the left side fully and the right side partly; the mesh fractions use a 1 mm threshold; the FK state used was all four limb switches set to 0 at once. Pole targets, fingers, face were not audited. Hinge behaviour was seen only on the head.
- Cost: one run, under load from seven other agents; the identity check covers the final analysis (best, qualifying, IK, body, pairs, liveness), not every raw response. The pruning rule and the sign-retry removal are tested on Rain only. The other eight rigs were not re-measured.
- The gain figures for IK ends (Rain, cartoon) and mirror pairs rely on truth-free checks (name consistency) and on the 8 limb truth pairs only; the IK end lists have false positives (section 5.2); I did not count a precision for them.
- Body control and hips are unsolved; both are on the list the first agent called open.
- The scoring uses a copy of `score.py` edited only for output paths. `rank.py` re-implements the A score and matches the original for the frozen and published v2 orders on all nine rigs (61/92 and 61/97).
- I did not open `rain_v2.1.blend`; only `.blend1` as the first agent did.

## 9. Files

- `code\` : copies of the first agent's code (changed only: `score.py`, `variants.py` write to `out\`), plus mine: `lab.py`, `rank.py`, `final_rule.py`, `lever.py`, `mirror2.py`, `measure_v2r.py`, `measure_v3.py` (v2 plus `geo_tree`, cost options), `run_measure_rain.py`, `cost_cmp.py`, `cmp_desc.py`, `conf.py`, `bodytest.py`, `grid1.py` to `grid3.py`, `probe_*.py`, `bfr.sh`.
- `out\` : raw results (`pose_audit*.json`, `probe_*.json`, `cost_nr_p1_rain.json` and `_resp.npz`, scores, tables).
- `logs\` : stdout/stderr of the headless runs.
