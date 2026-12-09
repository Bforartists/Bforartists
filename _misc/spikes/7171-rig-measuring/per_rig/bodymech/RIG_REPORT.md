# Rig report: Body Mechanics Jack and Jill (Rigify-generated, made by someone else)

Spike 7171, 6 Dec 2026. Folder: `D:\bfa_spikes_work\7171-measure\per_rig\bodymech\`. Everything here was run headless with `bforartists.exe -b --factory-startup` (build hash eee8ff2b189a), one run at a time, temp files on D:. Nothing in the shared `code\`, `results\`, `scripts\` was changed (I copied what I needed to `code\`). Paths in brackets are in this folder unless they start with `shared:` (= `D:\bfa_spikes_work\7171-measure\`). "Not checked" marks anything I did not run.

Leftover: `results\tmpbm_*.json`, `tmpre_*.json`, `tmp\res_*` are scratch files from my scoring loops. I wanted to delete them, the shell refused the delete command, so they are still there. They can be removed.

## 1. Reproduction (frozen measurer, unchanged)

`code\measure_frozen.py` has the sha256 listed in `shared:results\FREEZE.txt` (5a8c264d...). I reran it with `code\run_measure.py` (only the output folder changed) on both rigs. Files: `results\rep_bm_jack.json`, `rep_bm_jill.json` and the `_resp.npz`.

| item | Jack | Jill | source |
|---|---|---|---|
| A strict | 20/22 | 18/22 | `code\score.py` on `rep_*` |
| true control in the passing list (cap 12 / uncapped) | 21 / 21 | 21 / 21 | rep; `shared:results\heldFcap_*` for uncapped |
| B (saved `guess_*.json`, guess.py itself NOT rerun) | 20 | 18 | score.py with `shared:results\guess_bm_*.json` |
| guess.py alone (saved json) | 5 | 5 | same |
| body control | `torso` right | `torso` right | rep |
| switches found | 4 IK_FK (+ 14 other flips) | same | `shared:results\switches_heldF_*.json` |
| mirror pairs of the 8 limb joints, v1 / v2 | 1 / 7 | 1 / 7 | `shared:results\heldF_*`, `heldV2_*` |

**Difference from the report: none.** The new response arrays (`np.array_equal`), the analysis dict and the state hash are bit-identical to `shared:results\heldF_bm_jack|jill`. The run takes about 7 s per rig (3231 / 3228 evaluations).

Small remark: the 21 "in list" is the same capped and uncapped.

## 2. Why Jack scores 20 and Jill 18

The four extra Jill misses are not noise. Same 22 joints, same 132 candidate controls, same lock flags, same switch values (IK_FK = 0 on all four limbs). Jack and Jill differ in proportions (height 20.11 vs 19.39 units; spine bone heads e.g. `DEF-spine.003` head y = 0.21 vs -0.65) and in one property, `torso.torso_parent` (Jack 0, Jill 1).

**Exact cause (measured):** in Jill the control `chest` and the control `head` are classed as IK ends by the first report's IK detector. The IK term is the first key of the ranking, so an "IK" control sinks below `torso` even though it is the better FK answer.
- Rule in the detector: translate a control; if some bone moves 1:1, its chain root does not, and the chain bones turn in opposite senses, it is an IK end (`measure_frozen.py` lines 573-585).
- `chest`, translate Z (`resp.py bm_jill chest loc`): `DEF-spine.001` turns -0.020 rad, `DEF-spine.002` turns +0.009 rad (opposite sense, passes the 0.2 x largest filter). In Jack the same two bones turn +0.013 and +0.007 (same sense, rejected).
- `head`, translate Y: `DEF-spine.004` -0.031, `DEF-spine.005` +0.038 in Jill; -0.066 / -0.062 in Jack.
- The responses are 0.01 to 0.04 rad for a 0.19 unit nudge. A real IK limb bends 15 to 30 times more (section 4). The sign of such a small second-order bend depends on the rest curvature of the spine and neck, which differs between the two characters.
- Evidence it is deterministic: I reran both rigs at five translation step sizes (loc_frac 0.002, 0.005, 0.01, 0.02, 0.05; `results\loc*_bm_*.json`). Jill gives the same 18 and `chest`, `head` flagged at every size, Jack the same 20 and not flagged (script `code\run_exp.py`, scoring in section 9).
- Effect on keys (`code\keys2.py bm_jill heldF DEF-spine.003`): `chest` has key[0] = 2 (itself IK) against `torso` 1, so `torso` wins `spine3` and `head`, although `chest` has three live channels and moves 47 bones against 63.

**Not the cause:** `torso_parent`. I set Jill's to 0 in memory (`run_exp.py bm_jill expJillTP0 set:torso:torso_parent=0`): still 18, same four misses. I set Jack's to 1: 19 (it loses `hips`, because then `root` rigidly rotates the whole body and qualifies for every spine bone; Jill has that same extra competitor, which is why Jill's lists contain `root`). In Jack `torso_parent` = 0 means the torso is not parented to `root` (the driver on the Armature constraint weight; UI text "None (0), Root (1)"), so rotating `root` moves only 52 of 63 deform bones. `results\expJillTP0_*`, `expJackTP1_*`. Nothing is saved to the rig.

**What it says about fragility:** the score of two copies of one rig type differs by 2 joints because a 0.01 rad sign decides a first-rank ranking term. This is a hard rank key (+1 / +2), not a soft penalty, so one flipped detection changes the answer for every joint where that control competes. Also, the "pivot" tolerance is 8% of height (1.6 units here) and the torso passes the "rotates about its own head" test for all spine bones (pivots 0.06 to 3.8 units depending on channel), so the pass test itself does not separate torso from chest.

## 3. Truth audit (live rig, 0.3 rad rotations; 6 times the measurer's step)

Method: `code\audit_live.py` opens each rig, rotates every unlocked rotation channel of every pose bone by 0.3 rad in two states (S0 = file as is, S1 = the four `IK_FK` props set to 1 = FK) and records all 71 deform bones (`results\live_bm_*.npz`). `code\audit_off.py` / `audit_all.py` read it (`audit_all.py` prints the table below; per channel x/y/z: ratio of joint-bone angle to nudge @ pivot distance from the bone head, n = deform bones moved of 71). `code\explore.py` dumps bone collections, hide, hide_select, shape, locks, constraints (`results\explore_bm_*.json`).

Findings that apply to every row:
- All 21 truth/measured controls: `hide` False, `hide_select` False, custom shape set, no rotation locked. (`code` inline check, see section 9.)
- File default: `IK_FK` = 0 on all four limbs, and 0 = IK (the ORG limb bones' second Copy Transforms is influence 1.0; with IK_FK = 1 it is 0.0, `results\live_bm_*.json`). So at file default the 12 limb FK controls are dead (rotating them moves 0 deform bones) and sit in bone collections that are hidden (`Layer 9`, `Layer 15`, `FK`, all `is_visible` False). An animator opening the file sees IK controls, not FK ones. Truth is still correct as an FK description once `IK_FK` = 1 and the FK layer is shown. In S1 the FK control moves the joint at ratio 1.00, pivot 0.00 (all 3 axes); `hand_ik.L`, `foot_ik.L` go dead.
- The file has no actions at all (`bpy.data.actions` empty), so "sits in an existing action" cannot be used as a signal on these rigs.
- ORG-as-DEF convention: not used for these rigs. The truth JSON names DEF bones; `score.py` maps all 22 joints "exact" for both rigs.

Verdicts for every miss and for the hits. "V" = verdict.

| joint | truth | measured (frozen) | what the live data show | V |
|---|---|---|---|---|
| Jack spine1 `DEF-spine.001` | `hips` | `torso` | `hips`: z 0.98 (pivot 0.14), x/y only 0.50 about a point 1.4 units away; moves 17 bones. `torso`: 1.00 but rotates the whole body (71), pivot 0.64 / 0.06 | **truth acceptable (nothing rotates this bone 1:1 about its own head except the helper `tweak_spine.001`); measurement wrong** for a per-joint solver (it would turn the whole character) |
| Jack spine2 `DEF-spine.002` | `chest` | `torso` | `chest`: 0.50 on all axes, pivot 0.00, moves 55. `hips` z 0.50 too. `torso` 1.00 but whole body, pivot 0.23 / 2.1. The measurer lists `chest` (0.5) as a "coupled" control (`analysis.fk.coupled`) | **both valid in part**: the bone is driven half by `hips` and half by `chest` (Rigify blend). Truth is one of two half-controls. Measurement wrong |
| Jill spine1, spine2 | same as Jack | `torso` | same numbers (z 0.99 pivot 0.08; chest 0.50 pivot 0.00) | same as Jack |
| Jill spine3 `DEF-spine.003` | `chest` | `torso` | `chest` 1.00 on x/y/z, pivots 0.54/0.54/0.06, moves 55; `torso` 1.00, moves 71 | **truth right, measurement wrong** (cause: false IK flag, section 2) |
| Jill head `DEF-spine.006` | `head` | `torso` | `head` 1.00 / 1.00 / 1.00 pivot 0, moves 1-2 bones; `torso` pivot 5.2 / 5.2 / 0.15, moves 71 | **truth right, measurement wrong** |
| Jack hips `DEF-spine` (hit) | `torso` | `torso` | `torso` 1.00 whole body. The `hips` control also rotates it 1.00 about z (pivot 0.03; x/y pivot 2.0) and moves only 17 bones (pelvis and legs) | **both valid**: `torso` = body orientation, `hips` = pelvis alone. Truth encodes the first |
| spine3 (Jack hit), neck, head (Jack hit) | `chest`, `neck`, `head` | same | ratio 1.00, `neck` pivot 0, `head` pivot 0; all visible by default | truth right |
| clav_L/R | `shoulder.L/R` | same | 1.00, pivot 0, moves 25; visible | truth right |
| toe_L/R | `toe.L/R` | same | 1.00, moves 1; visible; live in both IK and FK state | truth right |
| uarm, farm, hand, thigh, shin, foot, L and R (12 hits per rig) | `*_fk.L/R` | same | live only with `IK_FK` = 1; 1.00, pivot 0.00 on all 3 axes; hidden collection by default; IK alternatives (`hand_ik`, `foot_ik`) exist and are the visible ones at default | truth right for FK; **both valid** in the sense that an animator at default sees the IK control. The measurement reports the right FK control and its state |

Counts: 22 joints per rig. Jack hits 20 (all truth right; hips "both valid"), Jill hits 18 (same). Misses: Jack 2 (both "truth acceptable, measurement wrong"), Jill 4 (2 of those, plus spine3 and head "truth right, measurement wrong"). **I found no joint where the truth is wrong.** The two spine middle joints are the only places the truth is a choice, and there no single 1:1 control exists.

## 4. Separating signal and the rule

Signal: how much the chain bends. For a control translated by the standard nudge, measure total bend of the chain bones (sum of the principal-axis rotation of each chain bone, rad) per (nudge / chain length). Dimensionless (the nudge is 1% of rig height). I call it IK strength.

| control | strength | note |
|---|---|---|
| Jill `chest` | 0.28 | false IK |
| Jill `head` | 0.34 | false IK |
| Rigify human `chest` | 0.11 | false IK |
| sky `IK_hand.L`, `IK_hand_assistant.L/R` | 0.68 | real IK, lowest real value among the nine rigs |
| Jack/Jill `hand_ik` 8.3 to 9.9, `foot_ik` about 10, Rigify tweaks 4.5 | | |
| mrb `jaw` 2.15, Rain `IK-Spine3` 3.2 | | |

Rule RA (no rig or bone names): an IK end must have strength >= 0.5. Implemented in `code\measure_bm.py` (copy of frozen v2 analyse + `ik_gate` and `ik_end_min` parameters, defaults = old behaviour). Offline on the saved response data of all nine rigs (`code\rule_eval.py`, `results\rule_eval.json`; baseline reproduces 61 / 92 / 97 of the first report):

| ranking order | rule | sky | rigify | mixamo | cartoon | Jack | Jill | MrBHead | doll | Rain | dev (3) | held (6) | all 9 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| frozen order F | none | 21 | 18 | 22 | 5 | 20 | 18 | 18 | 17 | 14 | 61 | 92 | 153 |
| F | RA | 21 | 18 | 22 | 5 | 20 | **20** | 18 | 17 | 14 | 61 | 94 | 155 |
| shape-first V1 (= v2) | none | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 6 | 14 | 61 | 97 | 158 |
| V1 | RA | 21 | 18 | 22 | 21 | 20 | **20** | 18 | 6 | 14 | 61 | 99 | 160 |

Gains: Jill +2 (spine3, head). Losses: none, on either order. Truth in list unchanged (187 / 189). Body control flags unchanged. The rule removes `chest` from the Rigify human's IK list and `chest`, `head` from Jill's, and keeps every IK end of the other seven rigs at threshold 0.5 (`code\gate_effect.py`: gate 1.0 would drop sky's three real hand controls, so 0.5 is deliberately low).

Honest limits of the rule: threshold chosen by looking at 3 false cases, all Rigify-type spines (Rigify human, Jill, and Jack for which it does nothing); the lowest real IK in the set is 0.68, so the margin on the real side is 0.5 vs 0.68. It does not touch Jack's two misses. **Helps my rig, neutral elsewhere; evidence of generality is weak.** Cartoon, Mixamo, doll, MrBHead have no or no relevant IK flags, so they could not show a loss.

Other rules tried, not adopted:
- RE (also require the IK end to move >= 0.8 of the nudge): removes all Rigify tweak false IK ends (Jack and Jill: leaves `foot_ik`, `hand_ik` and Jack's `root`), A unchanged on all nine, but it also deletes both of Rain's IK spine ends (first report counted these as found). Trade, not clean (`rule_eval.json`, "RA+RE").
- Specificity (moved bones outside the bone's subtree, `nout`) in place of or before `nmoved`: as a replacement no change; put before pivot/dof it costs 19 (F) and 9 (V1) points (`results\variants_bm.json`).
- Pivot before carry (prefer "rotates about its own head" over "carries children"): Jack and Jill 18 and 18 (hips and spine3 lost), MrBHead +1; all nine 157 (V1) against 160 (`results\variants_bm_pc.json`). Worse.
- The two joints no ranking can fix (spine1, spine2 on both rigs): there is no 1:1 control. The measurer already lists `chest` at ratio 0.5 as a coupled control for `DEF-spine.002`; `hips` (0.5 on z only) is not listed. A fix needs the solver to accept "two controls each carry half" (a coupling model), not a better rank. I did not build or test that.

## 5. The rest of the rig

Body control: `torso` in both, correct. It ranks first with 100% of bones rigidly carried (`rep_*.json analysis.body_ranking`). Jack: `root` is only 0.57 (torso detached from root, `torso_parent` = 0); Jill: `root` 1.00 (a tie broken by fewer dragged bones: 322 vs 346). Correct but depends on the same tie-break.

IK controls (`analysis.ik_candidates`; my checks against the live rig):
- Real IK ends found 4/4 per rig (`hand_ik.L/R`, `foot_ik.L/R`); real poles 4/4 (`upper_arm_ik_target`, `thigh_ik_target`). Both die at IK_FK = 1 (live check).
- False IK ends, as the first report says, yes: Jack `forearm_tweak.L/R`, `shin_tweak.L/R`, `root`; Jill `chest`, `head`, `forearm_tweak.R`, `shin_tweak.L`. Jill's tweaks flip only in switch state 1 and only one side each, so the false list is not mirror-symmetric. False pole: Jack `tweak_spine.003`. After RA: Jill loses `chest`, `head`; Jack is unchanged.
- Not found: `foot_heel_ik`, `upper_arm_ik` (base of the IK chain), no `foot_spin_ik` exists in these rigs (the first report names it for Rigify human).

Switches (`shared:results\switches_heldF_bm_*.json`, `results\live_bm_*.json`):
- 4 `IK_FK` props on `upper_arm_parent.L/R`, `thigh_parent.L/R`. Default 0.0, 0 = IK, 1 = FK: right (influence of the second Copy Transforms on the ORG limb bones is 1.0 at 0 and 0.0 at 1; confirmed in the live run). Flipping one makes exactly that limb's 3 FK controls live and its IK controls dead (hand_ik; foot_ik and foot_heel_ik for legs). Per-limb attribution works (states 6, 9, 11, 14).
- Hazard: the "best control, state 1" in the output is the all-flips state: it also sets `neck_follow` 0.5 -> 1.0, `head_follow` 0 -> 1, four `FK_limb_follow` and four `IK_Stretch`. Posing literally in state 1 changes how neck and head inherit rotation. The per-switch states exist in the data but the ranking reports state 1.
- Found but with no measured meaning: `neck_follow`, `head_follow`, `FK_limb_follow`, `IK_Stretch` ("no change in which controls are live"); `pole_vector` (flip changes no constraint influence).
- **Missed:** `torso.torso_parent` (Jack 0, Jill 1: a parent switch, driver on an Armature-constraint target weight, not on a constraint influence), and `IK_parent`, `pole_parent` on the limb parents (same mechanism). The finder only follows constraint influence and mute, so parent switches are invisible to it. This is the property that makes Jack and Jill differ structurally (root carries the torso or not). Not checked: whether flipping `IK_parent`/`pole_parent` changes anything.

Couplings and ratios: limb FK ratio 1.00, pivot 0.00 in both rigs (right). Spine: chest on `DEF-spine.002` 0.50 reported as coupled (right); `hips` on `DEF-spine.001` is 0.5 / 0.53 / 0.99 per axis, reported only as a one-channel qualifier with children not carried. Ratios per axis differ, the summary keeps one median. Locks: `hand_fk` and `foot_fk` locked in location (reported), tweaks with one live axis (reported).

Mirror pairs: v1 finds 47 pairs of which 8 are wrong (`f_index.02.R` with `f_index.01.L` etc., offline name check), only `toe` of my 8 joints. v2: 53 pairs, all 53 name-symmetric, 7 of the 8 limb joints. Of 60 possible name-symmetric pairs among the 132 controls v2 finds 53; missing: `shoulder.L/R`, both `VIS_*_ik_pole`, four `tweak_f_ring.*`. `shoulder.L` is missed because its head is 0.183 from the midline and the code skips any control closer than 2% of height (0.40 units) as "central" (`_mirror`, `abs(ha[0] - x0) < tol`). I checked the numbers; I did not rerun with a smaller tolerance. Channel maps: not checked (first report says unusable).

## 6. Would the solver work from this description?

As published (frozen v1/v2 result):
- Jack: 20 of 22 joints get the right control. **Hand corrections: 2 control choices** (spine1, spine2), and those two have no 1:1 control anyway, so even after correction a per-joint pose of the lower spine would be an approximation (`hips` 0.5, `chest` 0.5).
- Jill: 18 of 22. **Corrections: 4** (spine1, spine2, spine3, head); 2 with rule RA.
- For both: **4 switch settings** the solver must set (IK_FK = 1 on each limb, and not the other 10 flips of "state 1"); **2 bone-collection toggles** for a human (FK layers hidden); torso parent mode (`torso_parent`) is not in the description, so the solver would not know whether `root` carries the body.
- Body control, limb FK, shoulders, neck, toes, switch polarity and default are right and enough to pose arms and legs in FK once IK_FK is set.
- Wrong picks are not neutral: `torso` for `head` or `spine3` rotates all 71 deform bones about a point 5 units below, instead of 1 to 2 bones.

## 7. What I did not check / weak spots

- No visual or screenshot check; "what the animator sees" is from collection visibility, hide, select, shape and lock flags only. Not checked: bone colors, whether the UI panel (the disabled `rig_ui.py`; scripts are disabled by `--disable-autoexec`) changes layer visibility.
- The live audit is one pose, rest, with 0.3 rad single-axis rotations. Not checked: larger or combined rotations, both signs, nonlinear regions.
- The cause of the Jack/Jill difference is shown down to the sign of a 0.01 rad response and its independence from step size and `torso_parent`. I did not swap geometry between the rigs to prove that rest curvature is the root of the sign change.
- Rule RA threshold is fitted on three false cases from Rigify-type spines; margin to the lowest real IK end is 0.5 vs 0.68. No loss on the other seven rigs, but several of them cannot lose (no IK ends).
- B was re-scored from the saved `guess_*.json`; guess.py was not rerun.
- Truth audit of hits covered all 22 joints of both rigs from the table above, but the "animator would grab" judgement for hips (`torso` vs `hips`) is my reading of Rigify's design, not a measurement.
- Hand-correction counts assume the solver can read the per-switch states from the data; I did not run a solver.
- The variant runs (`variants_bm.py`) use the shared saved response arrays (read only); Rain's 45,000-evaluation run was not repeated.

## 8. Files (this folder)

`code\`: `run_measure.py`, `run_exp.py` (in-memory edits, loc step), `explore.py`, `audit_live.py`, `torsopar.py`, `audit_off.py`, `audit_all.py`, `keys.py`, `keys2.py` (+ `measure_dbg.py`), `resp.py`, `ikmargin.py`, `measure_bm.py` (rule RA), `variants_bm.py`, `rule_eval.py`, `gate_effect.py`; plus copies of the shared scripts. `bf.sh` runs Blender with a fresh `BLENDER_USER_RESOURCES` under `tmp\`.
`results\`: `rep_*`, `exp*`, `loc*`, `live_*`, `explore_*`, `rule_eval.json`, `variants_bm*.json`.
`logs\`: Blender output of every run.

## 9. Commands

`bf.sh rep_jack code/run_measure.py bm_jack measure_frozen rep` (and `bm_jill`); `bf.sh live_bm_jack code/audit_live.py bm_jack 0.3`; `bf.sh e1 code/run_exp.py bm_jill expJillTP0 set:torso:torso_parent=0`; `bf.sh s code/run_exp.py bm_jill loc0.005 loc=0.005`; offline: `python code/audit_all.py`, `python code/rule_eval.py`, `python code/variants_bm.py out.json`.
Inline checks (no script file): hide/select/lock of the 21 truth+measured controls from `explore_bm_*.json`; name-symmetry of mirror pairs; ORG mapping count from `score.score_rig(...)["rows"]`.
