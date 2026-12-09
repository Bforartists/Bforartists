# Review of the Rain v2 per-rig report (spike 7171)

Reviewer folder: `D:\bfa_spikes_work\7171-measure\per_rig\rain\review\`. Scripts in `code\`, results in `out\`, logs in `logs\`.
Build: `bfa_build_windows_Release_x64_vc17_Release`, always `-b --factory-startup --disable-autoexec`, fresh `BLENDER_USER_RESOURCES` under `review\tmp` (`code\bfrv.sh`). File opened: `rain_v2.1.blend1`, read only, never saved.
My offline harness `code\rv.py` is my own re-implementation of the FK candidate summary of `measure_v2.analyse` (same thresholds). It reproduces the frozen 153 and the published v2 158 over the nine rigs exactly, so the rule numbers below are computed independently of the investigator's `rank.py` / `lab.py`.

## Verdicts in one table

| # | claim | verdict |
|---|---|---|
| 1 | A strict 14, truth in list 19, body wrong, truth rank 10 of 971 | **holds** |
| 2 | truth table right for hips/spine/hands, thighs "both valid", twins undecided | **wrong on the twins**. The rig's own UI data decides: the `_Parent` twins are the animator's controls. Rescored: Rain 14 -> **12** at the published order, 19 -> **17** with gate+lever |
| 3 | spine misses caused by Stretch To, predicted 0.531/0.503/0.632 | **holds for bend on 5 of 6 channels**; one channel off (0.36 measured vs 0.53 predicted, not explained). The "not bendy bones" test is empty, and the spine **twist** is carried by B-bones that the measurer cannot see |
| 4 | gate +2, lever +3, 163 total, no loss | **numbers hold in-sample**. Leave-one-rig-out gives **no evidence** for either rule (the Rain fold is a coin toss: 160.5 vs 163). Lever's three picks depend on saved-state **visibility** as a tie-break; without it lever gives +1, not +3 |
| 5 | visibility not usable as a ranking key | **holds for "visible"** (0/22 sky, 10/22 BM, 9/21 cartoon reproduced). Does not contradict cartoon: "presented" (shape OR visible) holds for 100 % of truth controls on all nine rigs, and gives 169 on the frozen order, but is a no-op (158) on the published order |
| 6 | body control and hips not solved | **body: solvable on all nine rigs** with a measurable "core carrier" definition (8/9 as is, 9/9 with a nested-twin step; developed in-sample). **hips: not solvable as posed**, because the truth uses two conventions across the nine rigs |
| 7 | geometric parent finds hand/foot IK ends, six false positives; only cartoon and Rain change | **holds, imprecise**. Reconciled: 50 IK ends without a filter (cartoon's number, reproduced exactly), 31 with "end ratio >= 0.9", 25 only with an upper bound too. With ">= 0.9" as written there are 4 more false positives (`IK-Upperarm.L/R`, `Root_Upperarm.L/R`, ratio 1.37) |
| 8 | 18 properties missed (Armature target weights, 76 of 519 drivers); ACT-Lips are face sliders | **holds** (counts reproduced). A generic finder is cheap (~750 evaluations, ~10 s) if it measures the constraint targets, not control liveness. Liveness cannot see hinges at all |
| 9 | 22 465 evals / 337 s; 1180 never move; floor not estimated | **holds**. Floor estimated (13 626 evaluations, oracle) and tested live: dependency pruning without B-bone links gives **14 344 evaluations, 252 s** under load, body description identical, 5 nose bones differ |
| 10 | 2 human corrections left | **not honest as a number**. No solver was run. With the rig's own convention and the effects shown here it is 6 to 10 joints, depending on what the solver reads |

## 1. Reproduction (claim 1): holds

`code\c1_repro.py` -> `out\c1_repro.txt` (shared `score.py`, read only), `code\c1_bodyrank.py` -> `out\c1_bodyrank.txt`.
- heldF and heldV2: A strict 14, truth control in the qualifying list 19 (misses: spine1 to spine3). Same misses as the report.
- Body: measured `MSTR-Hips`. The saved list is capped at 8; uncapped, `MSTR-Pelvis` is **10th of 971**, its twin `MSTR-Pelvis_Parent` 11th.

## 2. Truth audit (claim 2): wrong on the twins

### 2.1 What the rig says about its own controls (live, `code\p1_cloudrig_meta.py`, `code\p2_layers.py` -> `out\p1_cloudrig_meta.json`, `out\p2_layers.json`)
The CloudRig UI script (`cloudrig.py` text block, dumped by the investigator in `..\out\text_cloudrig.py`) draws its panels from dictionaries stored on the armature data. I read those dictionaries and the layer names:

- **Layer names** (`rig.data["rigify_layers"]`, shown as buttons in the CloudRig "Layers" panel): Layer 1 = **"IK"**, Layer 2 = **"FK"**, Layer 3 = "Stretch", Layer 17 = **"IK Secondary"**, Layer 18 = **"FK Secondary"**. Only Layer 1 and 2 are on in the file.
- Layer 2 "FK" holds `FK-Upperarm_Parent.L/R`, `FK-Thigh_Parent.L/R` together with every other main FK control (`FK-Forearm`, `FK-Hand`, `FK-Shin`, `FK-Spine`, ...). `FK-Upperarm.L/R` and `FK-Thigh.L/R` are on Layer 18 "FK Secondary".
- Layer 1 "IK" holds `MSTR-Pelvis_Parent`, `IK-Hand_Parent`, `MSTR-Foot_Parent`; the inner `MSTR-Pelvis`, `IK-Hand`, `MSTR-Foot` are on Layer 17 "IK Secondary".
- `rig.data["fk_hinges"]`: the FK hinge snap operator of the arms and legs works on `FK-Upperarm_Parent.L/R` and `FK-Thigh_Parent.L/R`.
- `rig.data["ik_parents"]`: the IK parent switch works on `IK-Hand_Parent` and `MSTR-Foot_Parent`.
- `rig.data["ik_switches"]`: `double_first_control: 1` ("the first FK bone is doubled, has an extra parent bone"). The IK/FK snap hides both.

So in CloudRig's own terms the `_Parent` twin is the **primary** control (on the default-visible FK or IK layer, the one the UI operators act on) and the inner bone is the **secondary** offset control. Three truth entries and the body truth are therefore the secondary control: uarm L/R, thigh L/R, and `MSTR-Pelvis` (hips and body).

### 2.2 Rescore with the corrected truth (`code\c2_rescore.py` -> `out\c2_rescore.txt`)
Correction: uarm -> `FK-Upperarm_Parent.L/R`, thigh -> `FK-Thigh_Parent.L/R`, hips -> `MSTR-Pelvis_Parent` (or `MSTR-Hips`, same result).

| rule | Rain, truth as published | Rain, twins corrected |
|---|---|---|
| frozen | 14 | 12 |
| published v2 | 14 | **12** |
| v2 + gate | 16 | 14 |
| v2 + gate + lever | 19 | **17** |

Why: the inner twin and the `_Parent` tie on every feature until `nall` (rig bones dragged: 90 vs 91 for the upper arm), and fewer dragged bones wins, so the ranking always prefers the **inner, secondary** twin. The truth table happened to use the same twin, which hid this. Remaining misses with the corrected truth at gate+lever: hips, uarm L/R, thigh L/R.

### 2.3 Other points
- **Thighs "both valid" is conditional and inconsistent with the hand verdict.** `Root_Leg.L` turns the FK thigh only through `HNG-Thigh.L`, whose Armature constraint weights are driven by `fk_hinge_leg_left` (default 0 -> follows `Root_Leg`). With the hinge on, `Root_Leg` no longer rotates the FK thigh. So its validity depends on one of the 18 switches the measurer does not see. It sits on "IK Secondary" (Layer 17), not on the FK layer. The report calls `STR-Forearm3` (Layer 3 "Stretch", also an animator layer, also works mechanically) a wrong pick but `Root_Leg` valid. By the rig's layers both are non-FK picks.
- Hips: the investigator could not decide twins; the truth for hips is also ambiguous across rigs (section 6).
- Thighs: the investigator says `Root_Leg` wins on `mixed`. It wins one key earlier, on `dof` (3 passing channels against 2). Same outcome.

## 3. Spine and Stretch To (claim 3)

### 3.1 Prediction against measurement (`code\c3_spine.py` -> `out\c3_spine.txt`, saved data; live repeat in `out\p3_deps_twist.json`)
Stretch To targets confirmed live: DEF-Spine1 -> STR-Spine2, DEF-Spine2 -> STR-Spine3, DEF-Spine3 -> STR-Spine5, each target exactly at the bone tail. My prediction uses full 3D geometry per measured world axis:

| control -> bone | bend about X: predicted / measured | bend about Y (side): predicted / measured | twist about Z: predicted / measured |
|---|---|---|---|
| FK-Spine -> DEF-Spine1 | 0.531 / 0.496 | **0.532 / 0.360** | 0.010 / 0.010 |
| FK-RibCage -> DEF-Spine2 | 0.503 / 0.481 | 0.503 / 0.505 | 0.002 / 0.002 |
| FK-Chest -> DEF-Spine3 | 0.637 / 0.636 | 0.628 / 0.628 | 0.110 / 0.110 |

The lever explains 5 of the 6 bend channels within 0.04. FK-Spine's side bend is off by 0.17; the report writes "about 0.50" and does not mention it. Cause **not found**.

### 3.2 The bendy-bone test proves nothing, and twist goes through the B-bones
- The report's causality test sets `bbone_segments` to 1 and finds the same ratios. The measurer reads bone pose matrices; B-bone segments never change a pose matrix. The test cannot fail.
- Live (`code\p3_deps_twist.py`, `out\p3_deps_twist.json`): turning FK-Spine 0.2 rad about its own Y axis (twist) turns the pose matrices of DEF-Spine1/2/3 by 0.01 / 0.01 / 0.11 of that, the neck by 0.02. But the evaluated `GEO-rain_top` mesh turns **1.00** of the angle in the chest band (z 1.10 to 1.25, median vertex angle about the spine axis) and **0.59** in the belly band (z 0.90 to 1.05). FK-RibCage twist: chest 0.96, belly 0. FK-Chest twist: chest 0.52.
- So the spine twist reaches the mesh through B-bone roll and custom handles (307 bbone-handle links in the dependency data, 283 drivers on `bbone_*` properties). A pose-matrix measurer reports "no twist" for the whole Rain spine.

### 3.3 Is "one deform bone per joint, one control per joint" valid here?
- For bend: not as 1:1. The FK spine is a **lower-triangular** map: each control turns its own deform bone by 0.48 to 0.64 and everything above it by 1.0 (live: FK-Spine X turns DEF-Spine1 0.498, Spine2/3/Neck 1.0). That map is invertible (diagonal 0.48 to 0.64), so a solver that reads the full response matrix can pose the spine. A solver that assumes "control i rotates joint i by the same angle" gets spine1 half the angle and the rest twice as far as wanted.
- For twist: no. The twist is not in any deform bone matrix; it lives in the B-bone segments.
- The truth's assignment (FK-Spine for spine1, ...) is a naming of position order, not something the 22-joint model can confirm on this rig.

## 4. Rules (claim 4)

### 4.1 Gate recomputed (`code\c4_gate.py` -> `out\c4_gate.txt`, family table `out\c4_gate_family.json`)
Gate directly before `nall`, per order (A strict, rigs mixamo rigify sky jack jill cartoon doll mrb rain):

| order | base | + gate | change |
|---|---|---|---|
| V0 frozen | 153 | 150 | sky -3 |
| V1 shape first (= published v2) | 158 | **160** | rain +2 |
| V2 shape first, dof after nmoved | 149 | 155 | jack +2, jill +2, rain +2 |
| V3 shape first, no dof | 149 | 155 | jack +2, jill +2, rain +2 |
| V4 no dof, shape late | 144 | 145 | sky -3, jack +2, jill +2 |
| V5 shape, ik, nmoved, nall | 117 | 123 | jack +2, jill +2, rain +2 |

The report's numbers hold. Two things it does not say: (1) on three other orders gate also helps Jack and Jill (+2 each), which is real outside-Rain support; (2) at the published order the position matters: gate before `dof` gives Rain 18 but costs Jack and Jill 2 each; only "before `nall`" is loss-free, and that is the position where it can only break ties Rain has.

### 4.2 Leave-one-rig-out (Jack and Jill left out together; ties averaged on the held-out rig)
| what is chosen on the training rigs | held-out total of 198 |
|---|---|
| nothing (published v2 order, fixed) | 158.0 |
| published order, gate before nall on/off | 159.0 (Rain fold: tie, 15.0) |
| published order, gate at any position or off | 154.3 (Jack+Jill fold picks a position that costs them 4) |
| six orders, no gate | 142.0 |
| six orders x gate position | 136.8 |
| six orders, gate-before-nall on/off | 143.0 |
| published order, {gate, lever} on/off (`code\c4_loo_package.py`) | **160.5** (Rain fold: all four combinations tie, 16.5) |

In-sample the package scores 163. Out of sample the eight other rigs give no signal about gate at this position or about lever, so on the Rain fold the choice is a coin toss. Gate has some outside support only at orders other than the published one (Jack, Jill), and at two orders it costs sky 3. For comparison, the other agents' rules: the MrBHead rule scored 166 in its own leave-one-rig-out (178 in-sample), the doll rule about 156 per its reviewer. Gate+lever does not beat them out of sample.

### 4.3 Lever recomputed, and a hidden dependency on visibility
My own implementation of the lever as described (`code\c2_rescore.py`, function `lever_pool`) reproduces 19. But the lever's tie-break is `state, vis, shape, nall`, where `vis` is the saved-state visibility that the report rejects as a ranking key in 3.4. Without `vis` the lever picks `FK-Spine_Child` and `FK-Chest_Child` (hidden helpers) for spine1 and spine3: Rain 17, not 19 (161 total, not 163). So two of the three lever gains rest on visibility.
Also, the lever does not check for a Stretch To constraint; it is a pure geometric coincidence test (ratio about equal to the share of the bone beyond the control's head).

### 4.4 What would validate lever
- More rigs with mid-segment FK pivots on aim/stretch deform chains: other CloudRig characters (Blender Studio production rigs), rigs with spline-IK or Stretch-To spines and tweak bones, plus rigs where a helper shares the pivot (to test the tie-break without visibility).
- A mechanism check that does not use the ranking: read the Stretch To target of each deform bone and predict the share from geometry (as in 3.1); the rule should fire exactly where the prediction matches. Today it fires on 3 joints of 1 rig and on none of the other 8 x 22 joints: zero false fires, but no true held-out fire.
- A solver test: pose a target spine curve using the lever control with gain 1/share and check the deform-bone and mesh residual.
- A synthetic armature (Stretch To chain, pivot at 0.3/0.5/0.7 of the segment, with and without a twin helper) gives cheap held-out cases.

## 5. Visibility (claim 5): both statements are right, for different definitions (`code\c5_vis.py` -> `out\c5_vis.txt`)

| rig | truth controls | visible (enabled collection and not hidden) | shaped | presented (shaped OR visible) |
|---|---|---|---|---|
| mixamo | 22 | 22 | 0 | 22 |
| rigify | 20 | 20 | 20 | 20 |
| sky | 22 | **0** | 22 | 22 |
| bm_jack / bm_jill | 22 | **10** | 22 | 22 |
| cartoon | 21 | **9** | 21 | 21 |
| doll | 21 | 21 | 5 | 21 |
| mrb | 21 | 21 | 21 | 21 |
| rain (truth as published) | 22 | 17 | 22 | 22 |

| key put first | frozen order | published v2 order |
|---|---|---|
| none | 153 | 158 |
| visible | 133 | 123 (held-out 62, as the report says) |
| presented | **169** | 158 (no change) |

- The investigator's statement is right for "visible": it demotes the truth on sky, Body Mechanics and cartoon.
- The cartoon statement is right for "presented": no truth control on any of the nine rigs is both unshaped and invisible. Its 169 is on the frozen order; on the published order, which already puts `shape` first, "presented" changes nothing. In effect "presented first" = "shape first, but an unshaped visible bone counts as shaped", which is exactly what rescues the doll (17) that shape-first breaks (6).
- With the twin-corrected truth, Rain's truth controls become 22/22 visible.

## 6. Body control and hips (claim 6)

### 6.1 Body control: a measurable definition that is right on 9 of 9 (`code\c6_body.py` -> `out\c6_body.txt`)
"Core carrier": a control whose translation, in one switch state, moves the heads of the hips, spine1 to spine3, neck, head and both thigh deform bones by 0.8 to 1.25 of the nudge. Among those, the one that drags the fewest rig bones. Then "twin climb": while the pose parent of the pick is also a core carrier with the same moved deform set and drags at most 2 % more rig bones, take the parent.

| rig | truth | published rule | core carrier (state 0) | core carrier + twin climb |
|---|---|---|---|---|
| mixamo | mixamorig:Hips | right | right | right |
| rigify | torso | right | right | right |
| sky | torso | torso_assistant | torso_assistant | **torso** |
| bm_jack / bm_jill | torso | right | right | right |
| cartoon | torso | right | right | right |
| doll | waist.001 | waist | **waist.001** | waist.001 |
| mrb | bodyRoot | right | right | right |
| rain | MSTR-Pelvis (twin MSTR-Pelvis_Parent) | MSTR-Hips | **MSTR-Pelvis** | **MSTR-Pelvis_Parent** |
| right | | 6 | 8 | 9 (8 if Rain's truth stays MSTR-Pelvis) |

- Why it works where "coverage of all deform bones" fails: Rain's 372 deform bones are mostly face and fingers, so covering 77 % says little. Asking for the eight core joints is specific: `MSTR-Hips` fails because the chest and head do not follow 1:1, `FK-Chest` fails because the thighs do not move, `ROOT` drags more bones.
- The twin margin is wide: twins differ by 0.06 % (Rain) and 1 % (sky); the next parent step costs 7 % (Rain, ROOT_Child) to 118 % (cartoon, root).
- Weak points: I built it after seeing all nine rigs, it uses the truth skeleton's deform bones (in mode B the bones would come from guess.py), and the twin step needs the twin-corrected truth on Rain to count as right. "Lowest common pose ancestor of the thigh and spine1 controls" fails (3 of 9; hierarchies run through hinge helpers without parents).

### 6.2 Hips: the truth uses two conventions
Hips truth equals the body control on 6 rigs (mixamo, sky, rain, doll, jack, jill) and is a separate hips-only control on 3 (rigify `hips`, cartoon `hips`, mrb `hips`). Rain has a hips-only control too (`MSTR-Hips`, shaped `WGT_Hips`, Layer 1 "IK"), so by the Rigify/cartoon convention the Rain hips truth would be `MSTR-Hips`. Under either convention the measured pick (`STR-Spine1` or `DEF-Pelvis`) is wrong. A rule cannot be judged until the truth picks one convention.

## 7. IK ends (claim 7): reconciled (`code\c7_ik.py` -> `out\c7_ik.txt`)
My own implementation of the geometric parent (deform bone without deform parent gets the deform bone whose rest tail is within 1 % of height of its head; the published `analyse` then runs unchanged):

| Rain ik_end controls | count |
|---|---|
| deform tree (published) | 2 (`IK-CTR-Spine2`, `IK-Spine3`, end ratios 0.59 to 0.69) |
| geometric tree, no filter | **50** (= cartoon's number; 19 of them face controls at end ratio 0.5 to 0.8) |
| geometric tree, end ratio >= 0.9 | 31 |
| the report's list | 25 |

- The two reports agree: cartoon counted without a filter, Rain with one. The report's text says "at least 0.9"; as written that keeps 4 more false positives, `IK-Upperarm.L/R` and `Root_Upperarm.L/R` (end ratio 1.37 on DEF-Forearm2), and the spine ends at 1.37 to 1.51. The 25 only come out with an upper bound as well, which would also drop the spine ends; the report's own sentence about the spine ends is contradictory (ratio 1.5 in one place, 0.59 to 0.67 in another; the saved tree gives 0.59 to 0.69, the geometric tree 1.37 to 1.51).
- Precision on Rain at ">= 0.9": 16 real limb-end controls (counting the `_Parent` twins) out of 31, about half.
- "Only cartoon and Rain change": holds (rigify, sky and Jack get a few geometric parents, their lists do not change).
- I did not check that all five `ik_*` switches then classify as IK/FK.

## 8. Switches (claim 8): holds; generic finder is cheap if it measures the right thing
- Counts reproduced from the investigator's live dump (`..\out\probe_c.json`): driver kinds sum to 519, 76 write `constraints[].targets[].weight`, 18 properties are read only by those. The face sliders: the 23 Action-constraint influences per side are visible in `meta.switches` of the saved run; I did not re-probe them.
- Live (`out\p3_deps_twist.json`): `head_hinge` 1 (file): DEF-Head turns 0.00 under FK-Chest bend; `head_hinge` 0: 1.00. Confirmed.
- Generic method: (1) read every driver, keep the ones whose variables read a custom property; (2) group by property; (3) classify by what the driver writes: constraint influence (on/off switch), Armature target weight (parent-space or hinge), bone `hide` (visibility only), `bbone_*` (shape correctives). The expressions already say a lot (`var` / `1-var` = blend, `var==k` = selector). (4) Measure each property alone by nudging the **targets** of the constraints it drives and reading the owner's subtree, for each property value.
- Liveness (what the published finder uses) cannot detect a hinge or a parent switch: no control becomes dead or alive, only what it follows changes.
- Cost on Rain: 11 two-valued properties x 2 targets x 6 channels x 2 values, plus 5 four-valued selectors x 4 targets x 6 channels x 4 values, about 750 evaluations, about 10 s at 12.7 ms. A full measuring pass per property state would be about 26 states x 13 001 = 338 000 evaluations, over an hour. Estimate only, not run.

## 9. Cost (claim 9)
Saved data (`code\c9_cost.py` -> `out\c9_cost.txt`) and live dependency reads (`out\p3_deps_twist.json`, `out\p3_deps_nobb.json`):
- Published: 28 092 records + 17 413 sign retries = 45 505 (meta: 45 575, 606 s). Reproduced.
- Oracle floor (nudge only the channels of controls that do move a deform bone, no retry): 5 813 (state 0) + 5 723 (state 1) + 2 090 (per-switch states) = **13 626 evaluations, about 173 s**.
- Dependency pruning from rig data, all links (parent, constraint targets, drivers, B-bone handles): 2 101 of 2 204 candidates are upstream of a deform bone. That removes almost nothing (4 % of channels), because B-bone handles tie the face controls in.
- The same closure **without B-bone links** (a pose-matrix measurer cannot see them anyway): 1 039 candidates, 6 072 state-0 channels (47 %). It contains 1 022 of the 1 024 controls that ever move a deform bone; it misses 2 face controls (`TAN-STR-Nose_Main`, `_End`), and only 17 of its members never move one. That is close to the oracle.
- Estimate with that closure, no retry, state 1 at most the same set: about 14 200 evaluations, about 180 s + 26 s fixed.
- **Live test** (`code\r9_prune.py`, an unchanged copy of the investigator's `measure_v3.py` with `retry` off and `prune1` on, candidates restricted to the no-B-bone closure computed in the same run in 0.01 s; log `logs\r9.out.txt`; raw `out\prune_rain.json`, `_resp.npz`; comparison `code\c9_compare.py` -> `out\c9_compare.txt`): **14 344 evaluations, 252 s** (16.8 ms each, other agents were running; at 12.7 ms it would be about 190 s), against 45 575 / 606 s published and 22 465 / 337 s for the investigator's version. Rig hash unchanged. Same body ranking, same IK list, same mirror pairs. Best control per deform bone identical except 5 nose bones, qualifying lists differ on 16 face bones: the cost of the 2 missed nose controls. All 22 body joints unchanged. Controls left out simply have no liveness entry.
- Would a user wait 3 to 4 minutes? As a one-time "analyse this rig" step that is cached with the file and shows progress: plausibly yes. On every solve: no. Not tested with users.

## 10. "2 human corrections remain" (claim 10): not honest as a number
No solver was run, so 2 is a count of known wrong picks, not of failures. Counting what a solver would get wrong with the report's changes (gate, lever, geometric IK, mirror tie-break):

| item | count | why |
|---|---|---|
| hips | 1 | still `STR-Spine1` (agreed) |
| body control | 1 | agreed (my core-carrier rule would fix it) |
| uarm L/R, thigh L/R | 4 | picks are the secondary controls (`FK-Upperarm` on "FK Secondary", `Root_Leg` on "IK Secondary"); they work mechanically, but keys land on hidden bones, and `Root_Leg` stops working when `fk_hinge_leg` is on |
| spine gain | 0 or 3 | the lever names the right control but the description stores no gain; a solver that assumes 1:1 bends spine1 half as far and the rest double |
| spine twist | 0 or 3 | twist is in B-bones; the description says the spine cannot twist |
| head hinge | 0 or 1 | the measured response has DEF-Head 0 under the spine; a solver that assumes FK inheritance gets the head wrong |
| lever without visibility | 0 or 2 | if saved-state visibility is not allowed as a key (the report rejects it), spine1 and spine3 go to hidden `_Child` helpers |

So: 6 with the report's own definition of "works" applied consistently (hips, body, and the 4 secondary picks are at least "needs a decision"), and up to 10 distinct joints (adding spine1 to spine3 and the head; gain, twist and the visibility tie-break all hit the same three spine joints) for a solver that reads only the best control per joint. 2 holds only if the solver reads the full measured response matrix, accepts hidden secondary controls, and visibility stays in the lever.

## 11. New findings (not in the report)
1. The `_Parent` twins are CloudRig's primary controls (layer names, hinge and parent operators). The ranking systematically prefers the inner secondary twin because it drags one bone less.
2. Spine twist reaches the mesh only through B-bones: pose matrices 0.01, mesh 1.0 (chest) and 0.59 (belly).
3. One spine bend channel (FK-Spine side bend) is 0.36, not the 0.53 the lever predicts.
4. Lever's +3 depends on saved-state visibility (+1 without it).
5. `Root_Leg`'s validity as a thigh control depends on `fk_hinge_leg`, one of the unseen weight switches.
6. A body-control definition ("core carrier" + twin climb) right on all nine rigs (in-sample).
7. The hips truth mixes two conventions over the nine rigs.
8. Dependency pruning works only if B-bone handle links are left out; then it is near the oracle floor.

## 12. Not checked
- Mirror pairs (tie-break and near-axis rule, 64 of 72): not recomputed.
- IK/FK classification of the five `ik_*` switches with the geometric chain.
- Face sliders re-probed live; fingers; pole targets.
- The other agents' rules (doll, cartoon, mrb, rigify) recomputed with my harness; I only quote their numbers.
- Cause of the 0.36 side-bend ratio.
- Whether B-bone-based twist matters on other rigs (Rigify spines also use B-bones).
- Whether `rain_v2.1.blend` (not `.blend1`) differs.
