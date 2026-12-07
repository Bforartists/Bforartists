# Review of the MrBHead per-rig investigation (spike 7171)

Reviewer folder: `D:\bfa_spikes_work\7171-measure\per_rig\mrb\review\`. Nothing outside it was changed. Build `bfa_build_windows_Release_x64_vc17_Release`, `-b --factory-startup`, fresh `BLENDER_USER_RESOURCES` per run (`bf.sh`), one instance at a time. Rig loaded as data blocks (`code\rigload.py`, copy of the shared one).

My ranking code (`code\myrank.py`) was written from the rule text, not by editing `mine_base.py`. It reuses only shared, frozen pieces: `measure_frozen.analyse` for the IK list, and `score.map_truth_bone` / `truth.load` for the scoring convention. Cross-check: my V0 picks equal the frozen analysis picks on every joint of all nine rigs (`results\recompute.txt`, "mismatches: []").

## Verdicts

| # | claim | verdict |
|---|---|---|
| 1 | Reproduction 18 / 20 / B 16 / body right / mirror 5 of 8; truth right 22 of 22 | **holds**. Truth now checked live on all 21 controls, not 10. One side statement is wrong: the v1 finger mirror pairs are off by one segment. |
| 2 | spine2 tie 1.00, head 0.5 + 0.5, 1:1 test rejects the right control on exactly these joints | **holds**, with corrections on what a description must carry |
| 3 | rule = 178, held-out 117, B 161, no joint lost | **numbers hold exactly** (own code). **Honest out-of-sample value: 162** (range 158 to 166), not 178 |
| 4 | switches; hands not found; two traps | switch facts **hold**; hand cause **now isolated**; trap 1 **wrong diagnosis**; trap 2 **real but misexplained, and its "fix" does nothing** |
| 5 | thigh leak, cause open | **cause found**: order dependence through a dependency cycle. Only on MrBHead; 7 other rigs are order-independent bit for bit |
| 6 | 0 FK hand corrections with the rule | control names: **holds** (22 of 22). "a solver would work": **not shown**, and the description misses two things the solver needs |

## 1. Reproduction and truth

- Saved `heldF_mrb` scored with the shared scorer (`results\claim1_score.txt`): A 18, truth in list 20, B 16, guess-only 18, body `bodyRoot` right, mirror 5 of 8 truth pairs. The investigator's rerun, the `fixtag` run, my forward run and the saved run are identical (max diff 0.0; `results\cmp_runs.txt`, `results\order_fwd_mrb.json`).
- Truth, live on **every** truth control, every free axis, 0.05 / 0.3 / 0.8 rad (`code\probe_live.py couple`, `results\live_couple.json`, `logs\couple.out.txt`): all controls are in the visible `Layer 2`, shaped and not hidden. Each turns its joint about the joint's own head (pivot 0.0 mm) at relative gain 1.00, with three exceptions that are part of the rig: spine2 through `lowerSpine` (relative 1.00, world 2.00), head 0.50, and the clavicles stop at 20 degrees (gain 0.436 at 0.8 rad = 0.349 rad). Truth right 22 of 22: **holds** (spine3 = none is a convention).
- **Wrong side statement**: "the extra pairs found (switch bones, eye controls, finger controls) are right". In v1 the fingers are paired one segment off: `R_ringTip`-`L_ringMid`, `R_ringMid`-`L_ringRoot`, `R_ringRoot`-`L_ring` (same for index and pinky). The mirrored heads are 41 to 48 mm apart, inside the 69 mm gate (`results\mirror_check.txt`). v2 pairs them right. The arm-switch pair is "right" only by accident: both responses are the stale artefact of section 4.
- Minor: the investigator's "truth in list" uses an uncapped list (`list_cap=999`), the frozen tables cap at 12. V0 "in list" is 189 that way, the frozen table says 187.

## 2. Couplings (live)

`results\live_couple.json`; coupling rows `CPL` in `logs\couple.out.txt`.

| control | joint | world gain | relative gain | amplitudes |
|---|---|---|---|---|
| lowerSpine | spine1 (lowerSpine) | 1.00 | 1.00 | 0.05, 0.3, 0.8, all 3 axes |
| lowerSpine | spine2 (upperSpine) | 2.00 on X, 1.996 on Y/Z | 1.00 | same |
| lowerNeck | neck (lowerNeck) | 1.00 | 1.00 | same |
| lowerNeck | upperNeck (not one of the 22 joints) | 2.0 / 1.985 | 1.00 | same |
| lowerNeck | head | 2.5 / 2.43 | **0.50** | same |
| head | head | 0.50 | **0.50** | up to 1.5 rad |
| root, bodyRoot, characterRoot | all spine and head bones | 1.00 | **0.00** | same |

- The tie is exact: for a combined rotation (X 0.4, Z 0.3, Y 0.2) the local rotation of `upperSpine` equals that of `lowerSpine` to 4e-8 rad. It is the **same local rotation in each bone's own frame**, not the same world axis: the frames differ by about 7 degrees, hence 1.996 instead of 2.0 on two axes.
- The head is `slerp(own, neck, 0.5)` (Copy Rotation, local, replace, influence 0.5): exact to 2e-7 rad in every combined test. A linear model "0.5 x head + 0.5 x neck, as rotation vectors in the head's frame" is off by 0.05 to 0.28 degrees at 0.3 to 0.6 rad and 1.25 degrees at 1 rad. That is good enough for an iterating solver.
- The 1:1 world test rejects the true control on exactly spine2 and head. These are the only two joints missing from the qualifying list (A in list = 20). spine1 and neck were lost by ranking (rigid carry), not by rejection. **Holds.**

**What the description must carry, and what the rule's description misses** (`results\mrb_description_spine_head.txt`):
1. A gain per (control, joint) in the joint's own local frame. The rule stores it: head <- `head` 0.50.
2. That one control drives several joints with the same local rotation (spine1 + spine2; neck + `upperNeck`). The rule's description shows this only indirectly: the same control is best for two bones. **`upperNeck` is not one of the 22 joints.** A solver on the 22-joint skeleton has to know that turning the neck control by t turns the head base by 2t in the world. Otherwise it misplaces the head by t (20 degrees of neck gives 20 degrees of error).
3. The neck's share of the head. `lowerNeck` -> head passes the axis test on **1 of 3 axes only**: the relative axis lies 35 degrees off the control axis (axis_dot 0.82 < 0.9), because the copy is applied in the head's frame. So the description lists `lowerNeck` for the head as "mixed", with one channel. A solver reading it would miss two thirds of the neck's effect on the head.
4. The clavicle limits of plus or minus 20 degrees (Limit Rotation). Only locks are reported.

## 3. The rule

### 3.1 Recompute (own code, saved responses): holds

`code\recompute.py` -> `results\recompute.txt`, `results\recompute.json`.

| rig | V0 | MrB rule | doll rule R | cartoon rule R |
|---|---|---|---|---|
| sky | 21 | 21 | 21 | 21 |
| Rigify | 18 | 18 | 18 | 18 |
| Mixamo | 22 | 22 | 22 | 22 |
| cartoon | 5 | 20 | 20 | **21** |
| Jack | 20 | **21** | 20 | 20 |
| Jill | 18 | **21** | 18 | 18 |
| MrBHead | 18 | **22** | 18 | 18 |
| doll | 17 | **18** | **18** | 17 |
| Rain | 14 | **15** | 14 | 14 |
| **sum A** | 153 | **178** (held-out 117) | 169 | 169 |
| **sum B** | 137 | 161 | 153 | 152 |

The per-rig numbers equal the investigator's `final_eval.json` on all nine rigs, A and B. No joint that V0 gets right is lost by the rule. The doll and cartoon rules also reproduce their reports (169 each).

### 3.2 Joint by joint: what each rule gets that the others miss

| joint | truth | MrB rule | doll R | cartoon R | what decides it |
|---|---|---|---|---|---|
| cartoon spine2 | ribs | MCH-ribs.flex | MCH-ribs.flex | **ribs** | only "presented first" |
| doll hips | waist.001 | **ok** | **ok** | waist | pivot/mixed before shape |
| cartoon, 15 joints | DEF/MCH helpers in V0 | ok | ok | ok | any shape/presented key |
| Jack spine2, Jill spine2 | chest | **ok** | torso | torso | relative test |
| Jill spine3, Jill head | chest, head | **ok** | torso | torso | carry2 instead of rigid carry |
| MrB spine2, head | lowerSpine, head | **ok** | root | root | relative test |
| MrB neck | lowerNeck | **ok** | root | root | carry2 |
| MrB spine1 | lowerSpine | **ok** | bodyRoot | bodyRoot | dropping the rigid-carry tail key, then fewest moved bones |
| Rain spine2 | FK-RibCage | **ok** | STR-Spine1 | STR-Spine1 | relative test plus dropping the rigid-carry key |

The MrB rule gets every joint the other two get, except cartoon spine2. Putting "presented" first in the MrB rule gives **179**, the union (`results\ablate.txt`).

### 3.3 Does a simpler rule with a reason behind each key do as well?

Ablation of the MrB rule (`code\ablate.py` -> `results\ablate.txt`):

| change | A | joints |
|---|---|---|
| MrB rule | 178 | |
| without carry2 | 169 | -4 Rigify (uarm, thigh), -5 Jack/Jill |
| without pivot | 169 | +2 cartoon, -11 (doll 5, Rain 3, Rigify 2, Jill 1) |
| without mixed | 172 | +1 cartoon, -7 (doll 5, Jill 2) |
| without shape | 162 | -15 cartoon, -1 doll |
| relative test off | 173 | -5 (Jack, Jill, MrB 2, Rain spine2) |
| rigid carry kept in the tail | 176 | -2 (MrB spine1, Rain spine2) |
| band 0.5-2.0 | 174 | -4: Jack spine2, Jill spine2, MrB head, Rain spine2 (the report's section 5 says "loses head": it loses 4) |
| band 0.3-3.0 or 0.25-4.0, pivot 0.5 % or 2 %, carry2 0.3 | 178 | same joints |
| carry2 0.9 | 176 | -MrB neck, head |
| shape -> presented | 177 | -doll hips |
| presented first, then the rule | **179** | +cartoon spine2 |

- Every key has a reason, and every key is needed. The relative test asks whether the control changes the joint angle (the solver's degree of freedom). carry2 asks whether the children follow, which rules out counter-rotating helpers. pivot asks whether it turns about the joint head. mixed asks whether all its open axes act on this joint. shape asks whether the animator is shown it. Dropping any one key costs 2 to 16 joints. None of the "simpler" orders I tried (pivot, mixed, shape; presented first; doll or cartoon order plus the relative test) beats 175. So within these features the searched rule is already about as simple as it can be. The "reasons" were written after the fact, though, and each key also has rigs where it hurts (pivot costs cartoon 2, mixed costs cartoon 1).
- The rigid-carry drop: in my leave-one-out (setting C below) the tail without rigid carry is chosen even with MrBHead held out, because Rain supports it too. So the +2 is not fitted to MrBHead alone.

### 3.4 Leave-one-rig-out (own search, Jack + Jill one fold, thresholds chosen too)

`code\search_grid.py` (all 78 661 orders of up to 4 of the 18 features, for each of 15 threshold settings: relative band off / 0.5-2.0 / 0.4-2.5 / 0.3-3.0 / 0.25-4.0, times pivot 0.5 / 1 / 2 % of height, times tail with or without rigid carry: 2.36 M rules), `code\loo_grid.py` -> `results\loo.txt`. The search reproduces 178 in-sample (9 rules reach it). Ties on the training rigs are broken by "shortest order, then first setting". The range over all tied choices is given beside it.

| setting | LOO total | range over ties | note |
|---|---|---|---|
| A. investigator's: thresholds fixed, old tail, 9 folds | 166 | 147-167 | reproduces the investigator's 166 |
| B. same, Jack+Jill one fold | 166 | 143-167 | |
| C. thresholds fixed, tail chosen | 169 | 158-173 | |
| **D. thresholds + tail + order chosen, Jack+Jill one fold** | **162** | **158-166** | **the honest number** |
| E. as D, 9 folds | 162 | 162-166 | |
| F. train on 3 dev rigs, test on 6 held-out | held-out mean 93 of 132 | 74-117 | 124 320 rules tie on the dev rigs: the dev rigs choose nothing |

Per fold in D: sky 21, Rigify 18, Mixamo 22, cartoon 16, Jack+Jill 42 of 44, MrBHead 22, **doll 6**, Rain 15. With the doll held out, the free pivot threshold (0.5 %) and the order `carry2,shape,pivot,dof` fit the other rigs one point better, and the doll drops to 6. The cartoon fold falls back to `dof` instead of `mixed` (16). So: **honest estimate 162 of 198 (158 to 166), +9 over the frozen 153, not +25.** The spread comes almost entirely from two rigs (doll, cartoon) that each need their own key in a specific place.

## 4. Transform-channel switches

### 4.1 Facts that hold
The switch table (four bones, influence = plus or minus 10 x channel, 0 = FK, default FK) matches the drivers and Limit Location ranges in `rigdump.json`. In my probes, influence 0.1736 at a 0.0174 nudge matches the 10x slope.

### 4.2 Why the hand IK controls are not found: isolated
`code\hand_ik_why.py` -> `results\hand_ik_why.txt` (replays the frozen IK test on `xfF_mrb`); `code\probe_live.py handik` -> `results\live_handik.json` (both nudge directions, arm in IK, settled).
- On the two axes across the arm, the nearly straight arm swings as one piece. Upper arm and forearm turn the same way (projections -0.045, -0.045), and the frozen IK test rejects any chain that does not bend in opposite senses ("aim helper").
- On the axis along the arm the measurer nudges outward (+). The arm is almost straight, the hand cannot follow (hand ratio 0.23 < 0.5) and the elbow only straightens. Because *something* moved, the adaptive sign never tries the minus side.
- Live, the minus side along the arm passes the frozen test: hand ratio 1.00, opposite senses, root ratio 0.00 -> `frozen_ik_end = True`. The legs pass because the knee is bent at rest.
- So the cause is: one-sided nudge plus the opposite-sense rule on a straight 2-bone chain. Fix: try both signs for location channels, or accept "end follows 1:1, root stays" without the sense test when the chain is straight.

### 4.3 The cause of both traps: a dependency cycle in the rig
Blender prints it when the rig loads (`logs\couple.err.txt`, also in the investigator's own `rep_mrb.out.txt` and the shared `heldF_mrb.out.txt`; none of the reports mentions it): **7 dependency cycles**. Each switch bone is a *child* of the bone whose Copy Rotation influence it drives (`L_legIK_FKSwitch` under `L_thigh`, `L_armIK_FKSwitch` under `L_arm`, and the same on the right). Blender breaks the cycle, so the thigh/arm constraint reads the driver value of the **previous** evaluation. Shin, foot, forearm and hand are not in the cycle and are up to date.

Live sequence (`code\probe_live.py stale` -> `results\live_stale.json`):
- Leg switch nudged -0.0174: influence 0.1736 on all four leg constraints, but the thigh does not move (lagging); shin, foot and toe do.
- Restore, evaluate: all influences read 0, yet the whole L leg is still turned 8.3e-5 rad. The thigh is applying the stale 0.17.
- Evaluate again with nothing tagged: same (nothing is re-evaluated). `update_tag` + evaluate: clean. **The next nudge of any bone also re-evaluates and absorbs the residual into its own response.**
- Arm switch: the +0.0174 nudge gives only 1.7e-5 during the nudge (under the 2e-5 "moved" gate, because the arm lags). The next evaluation shows 7.0e-4 rad on arm, forearm, hand and 12 finger bones.

### 4.4 Trap 1 ("IK solver residue of 4e-3 rad makes dead FK controls look live"): wrong diagnosis
The 4e-3 is not solver residue. It is the FK-to-IK rest difference of the arm (4.0e-3 rad; thigh 4.8e-4), showing up because the state baseline was taken after **one** evaluation, while the arm/thigh still lagged. `live_switch.py` and `live_fkdead.py` both do `update_tag(); evaluate()` and then a second `evaluate()` that re-evaluates nothing. Live check (`code\probe_ikdead.py`, `results\live_ikdead.json`): with a single-evaluation baseline, nudging the dead `L_arm` "moves" arm and forearm 0.00402. With a baseline after two tagged evaluations it moves **nothing** (exactly 0), and so does `L_forearm`; the legs the same way (0.00048 -> 0). The 2e-5 "moved" gate works fine in IK states once the baseline is settled. The same artefact sits in the investigator's switch-extension run: every one of the 376 state-1 responses has the thighs at 4.8e-4 and the arms at 4.0e-3 rad, and states 2 to 5 carry the same constant offsets on the bones of the *other* switches (`results\xf_state1_baseline.txt`). The reported "arms 1e-5 rad rest difference between states" has the same cause; the real arm difference is 4e-3.

### 4.5 Trap 2 (stale offset until `update_tag`): real, but the fix is a no-op
- `measure_fixtag.py` calls `update_tag()` after each restore but adds no evaluation. The next nudge's evaluation is still the first one after the restore, so it still carries the residual. That is why `fixF` equals the frozen run bit for bit. The report reads that identity as "the stale state does not matter". In fact it shows the fix did nothing. `measure_xf.py` carries the same no-op "MRB FIX".
- What it corrupted on MrBHead (`code\order_test.py`, modes `rev` and `settle` = `update_tag` + evaluate twice after every nudge; `results\order_*_mrb.json`):
  - `R_thigh` rot X (right after `L_legIK_FKSwitch` in candidate order) gets 4 extra L-leg bones. The dead `L_thighIK` rot X (right after `R_legIK_FKSwitch`) looks live with 4 R-leg bones.
  - **Both arm-switch responses are phantoms.** The + nudge reads as "not moved" (lag), the - nudge is clamped to 0 by Limit Location but "moves" 15 bones through the residual of the + nudge, so the record says sign -1 (wrong direction) with a response that is pure artefact. Settled, the sign is +1.
  - Every switch nudge's own response lacks the thigh/arm part.
- Effect on scores: none on A or B (V0 18, rule 22, B 16/19 both ways). Mirror: the thigh pair comes back (v1 5 -> 6 of 8, v2 6 -> 7) (`results\rescore_settle_mrb.txt`).
- **Does the measurer leave the rig changed?** No. Live (`code\probe_live.py endstate`): the evaluated pose of all 133 bones and all constraint influences (evaluated and original) are identical before and after a full `collect`, diff 0.0. The last control nudged is `R_toeIK`, not a switch. But the "unchanged" hash **could not have seen it** in any case: it hashes inputs (channels, properties, original influences), never the evaluated matrices. If a run had ended right after an arm-switch nudge, the user's rig would show the arm 7e-4 rad off until the next redraw, and the hash would still say "unchanged". The hash is a check of inputs only.
- **Other rigs**: reverse-order and settled re-collections are **bit-identical** to the saved runs on sky, Rigify, Mixamo, cartoon, Jack, Jill and the doll (0 differing responses out of 383 to 4 584 each; `results\order_rev_*.json`, `order_settle_*.json`). Only MrBHead has armature dependency cycles in the shared logs (sky has one material cycle). Rain: see section 7.

## 5. The "thigh leak": cause found

It is the lag of section 4.3, and it is order dependent. In the frozen candidate order `R_thigh` comes right after `L_legIK_FKSwitch` (`results\order_dump.txt`, lines 341-342). Nudged alone, `R_thigh` is clean (live S5). Put `breath` between the two and `breath` takes the leak instead (S6). With a settle after each nudge it is gone (S4). In reverse order the leak moves to `R_toe` / `L_toe` axis X, the controls that then follow the switches. So yes: on this rig the measurements depend on the nudge order. Only by up to 7e-4 rad, and on the next response only. It does not change any FK pick here, but it did change the mirror pairs, the arm-switch sign and the liveness of `L_thighIK`. On the seven other rigs I re-collected, order makes no difference at all. This does not undermine the tables of those rigs.

## 6. "0 FK hand corrections with the rule"

The control names are right: 22 of 22 under the rule (my code), and every truth control was verified live. No solver was run, by the investigator or by me. Section 2 lists what a solver reading the rule's description would get wrong: the neck's effect on the head base (2t, through `upperNeck`, which is not a joint) and on the head (passes on 1 of 3 axes), the spine1/spine2 tie as a missing degree of freedom (asked for spine1 = 20 and spine2 = 10 degrees, the best it can do is 15 and 15), and the clavicle limits. **Not shown.**

## 7. Rain order test

**Not checked.** The reverse-order re-collection of Rain hit my 40-minute timeout (`logs\ord_rev_rain.*`, exit 124). The saved Rain run took 606 s on its own, and the machine was shared with other agents. Rain's shared log shows no dependency cycle, so the MrBHead mechanism is absent. A different order effect on Rain is not excluded.

## 8. What I did not check

- No solver of any kind. No full-file open (the build cannot open it).
- Rain: no order test completed (timeout). The other eight rigs were re-collected in reverse order and with settling.
- Carry2 fraction kept at 0.5 in the leave-one-out grid (the ablation shows 0.3 to 0.7 make no difference, 0.9 costs 2).
- The leave-one-out uses the investigator's 18 features; with "presented" added the space is larger and the honest number could move either way.
- The B numbers use the first agent's `guess_*.json`, not re-run.
- Whether the measurer's extra tracked bones (`tmp\extra_<rig>.json`, taken from the truth skeleton) bias other rigs: for MrBHead the list adds nothing (all are weighted deform bones).

## Files

`code\`: `probe_live.py` (couple, stale, handik, endstate), `probe_ikdead.py`, `order_test.py`, `myrank.py`, `recompute.py`, `ablate.py`, `search_grid.py`, `loo_grid.py`, `rescore_settle.py`, `hand_ik_why.py`, `cmp_runs.py`, `look_order.py`, `check_grid.py`. Copies of the shared `measure_frozen.py` (sha 5a8c264d..., same as FREEZE), `measure_v2.py`, `rigload.py`, `score.py`, `truth.py`.
`results\`: `live_*.json`, `order_*`, `recompute.*`, `ablate.txt`, `loo.txt`, `claim1_score.txt`, `mirror_check.txt`, `hand_ik_why.txt`, `xf_state1_baseline.txt`, `mrb_description_spine_head.txt`, `rescore_settle_mrb.txt`, `cmp_runs.txt`, `order_dump.txt`. `tmp\grid_scores_L4.npz` + `grid_index_L4.pkl` (the 2.36 M rule scores). `logs\`: one pair per Blender run.
