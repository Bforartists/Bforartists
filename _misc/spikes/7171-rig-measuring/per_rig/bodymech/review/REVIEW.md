# Review: Body Mechanics Jack and Jill (spike 7171)

Reviewer, 6 Dec 2026. Folder: `D:\bfa_spikes_work\7171-measure\per_rig\bodymech\review\`.
All runs headless: `bforartists.exe -b --factory-startup --disable-autoexec`, fresh `BLENDER_USER_RESOURCES` and `TEMP` under `review\tmp\` (`bf.sh`), one instance at a time. Nothing outside this folder was changed. Nothing written to C:. The .blend was never saved; every probe ends with the frozen state-hash check, all "unchanged True".
`code\measure_frozen.py` is a byte copy of the shared frozen measurer (same sha 5a8c264d...). Paths below are relative to this folder.

## Verdicts in one table

| # | claim | verdict |
|---|---|---|
| 1 | Reproduction bit-identical, A Jack 20 / Jill 18, body `torso`, 4 IK_FK | **holds** |
| 2 | Jill loses spine3 and head from a sign flip; root cause "rest curvature or proportions" | **holds, root cause now proven** (see below). The fragility is worse than stated: a single pose change flips results on both rigs |
| 3 | No wrong truth; spine1/spine2 have no 1:1 control | **holds**, and stronger: no visible control isolates *any* spine joint |
| 4 | FK controls dead at default, hidden; IK route 4/4 ends, 4/4 poles | **holds** for the rest pose. IK route is enough in DOF, but the detector loses `hand_ik` on a stretched arm, and the switch set needed for the IK route is the one the finder cannot see |
| 5 | Rule RA (strength >= 0.5), +2 Jill, no loss on nine rigs | **holds at the default step only.** The threshold is step-dependent; at loc step 0.05 the real and false cases swap order. One number in the report is wrong (`foot_ik` is 18, not 10) |
| 6 | State 1 flips 14 props; parent switches invisible | **holds, and the finder has a second blind spot**: `pole_vector` is driven through constraint *mute*, and the finder's effect test only reads *influence*. 13 of 19 effective switches are missed or never flipped |
| 7 | Jack 2 corrections, Jill 4 (2 with RA) | **not shown.** Count is too low once the switch state is included, and it depends on the pose the rig is measured in |

## 1. Reproduction

Script: `code\sweep.py bm_jack|bm_jill rep base` (frozen collect + analyse, default steps), check `code\repro_check.py`, result `results\repro_check.json`.

- Every array (`rot`, `dpos`, `R0`, `H0`, `H0_state1..15`) is `np.array_equal` to `shared:results\heldF_bm_*_resp.npz`. The analysis dict is identical. The investigator's `rep_*` arrays are also identical.
- A strict 20 / 18, in-list 21 / 21, B 20 / 18 (saved guess files), guess-only 5 / 5, body `torso` / `torso`, 14 flipped switches. Same as reported.
- I read `score.py` and `truth.py`. The truth comes from the 7175 skeleton JSONs (`skel_bm_*_after.json`), not from the measurement. No self-comparison found. `score.py` maps all 22 joints "exact".
- Not checked: `guess.py` itself (not rerun by me either).

## 2. Jack against Jill: the cause, proven

The chest/head "IK end" test asks whether the chain bones below the moved end turn in opposite senses. In both rigs the flagged nudge is along the chain's own length (chest local Z, head local Y). The Rigify spine is built from stretch-to bones between interpolated tweak points. Pushed along its length, each bone turns according to which side of the nudge axis it leans. So the test passes when two consecutive bones lean to opposite sides (a zig-zag), and fails when they lean the same way.

Rest lean (pitch in the Y/Z plane, degrees, from `results\curv_*.json`):

| bone | Jack | Jill |
|---|---|---|
| DEF-spine.001 | +11.3 | **-10.7** |
| DEF-spine.002 | +6.9 | +6.5 |
| DEF-spine.004 (neck) | -22.3 | **-7.0** |
| DEF-spine.005 (neck) | -21.3 | **+9.2** |

Jill has a zig-zag in both places, Jack in neither. That is the "rest curvature" in a precise form.

Predictive test (`code\curv_sweep.py`, only `chest`, `head` nudged, state 0):
- Jack, rotate `hips` X: chest becomes an IK end exactly when DEF-spine.001's lean crosses to negative (no flag at +0.4 rad / pitch -0.12 deg, flag from +0.5 rad / pitch -2.98 deg on). `results\curv2_bm_jack.json`.
- Jill, rotate `hips` X the other way: the chest flag disappears exactly when DEF-spine.001's lean turns positive (-0.4 rad, pitch +0.74). `results\curv2_bm_jill.json`.
- Jill, rotate `neck` +-0.2 rad (11 deg): both neck bones then lean the same way and the head flag disappears in state 0.
- Rigid control: rotating `torso` +-0.3 rad changes no flag on either rig (relative geometry unchanged).

Effect on the score (full frozen runs, `code\sweep.py`, scored by `code\score_sweep.py`, `results\score_sw.json`):

| pose (one control, file otherwise default) | Jack A | Jill A |
|---|---|---|
| rest | 20 | 18 |
| `hips` X +0.5 rad (Jack) / -0.5 rad (Jill) | **19** (loses spine3) | **19** (gains spine3) |
| `neck` X +0.2 or -0.2 rad | 20 | **19** (gains head) |
| `chest` -0.2, `torso` +0.3, arms bent / straight / stretched, knees 40 and 80 deg | 20 | 18 |

So the "Jack 20, Jill 18" gap is not a property of the rigs. It is a property of the rest pose they happen to be in. A 29 deg hip tilt makes Jack score like Jill; an 11 deg head nod makes Jill closer to Jack.

What it says about fragility, generally:
- A hard first rank key is decided by the *sign* of a 0.01 to 0.04 rad second-order response. Any control whose chain is nudged along its length can flip with the pose. That covers every spine, neck and tail.
- The false tweak "IK ends" (`forearm_tweak`, `shin_tweak`) appear and disappear between poses and switch states on both rigs (see `IKend-diff` column in `score_sw.json`). Their strength is a stable 4.5, so here it is the sign test, not the threshold, that wobbles.
- On a stretched arm (`hand_ik` pulled 10% past reach, `IK_Stretch` = 1, the file default) `hand_ik.L/R` are no longer detected as IK ends at all, on both rigs. The chain only stretches, nothing bends.
- Other rigs: any measurement taken in a posed scene (an animator's current frame) can give a different description than at rest. I only tested this on Jack and Jill.

## 3. Truth audit of the spine

Script `code\spine_live.py` (live, every axis, both signs, 0.05 and 0.3 rad), reports `code\spine_report.py`, `code\spine_lsq.py`. Results `results\spine_bm_*.json`, `spine_lsq.json`, `spine_smooth_fit.txt`.

- The investigator's numbers reproduce: `hips` on DEF-spine.001 is 0.50 / 0.53 / 0.99 (x / y / z) with pivot 1.45 / 1.34 / 0.14 (Jack); `chest` on DEF-spine.002 is 0.50 on all axes, pivot 0; `torso` 1.00 on all, moves 71 bones. Linear: same ratio at 0.05 and 0.3, both signs.
- Rotating `hips` and `chest` together does **not** add up to 1:1 on spine1 or spine2 (0.50 / 0.51 on x / y). The other half is simply not there.
- In joint terms (each bone relative to its parent), `hips` rotates the pelvis 1.0 and bends spine1 and spine2 by 0.5 each the other way; `chest` bends spine2 and spine3 0.5 each, and also the neck and head joints 0.5 (because `neck_follow` = 0.5, `head_follow` = 0). Only the hidden `tweak_spine.001/.002` give a full bend, and each bends two joints.
- Least squares with all visible controls (`torso`, `hips`, `chest`, `neck`, `head`): a target that rotates one spine joint alone leaves 54% to 99% of it unreachable. An even forward bend over spine1-3 leaves 33%. Same in both rigs.

So: no joint where the truth is wrong (I agree). But "chest" for spine3 is also not a clean 1:1 joint control; it bends spine2 and spine3 half each (it passes because the measurer judges world rotation of the bone, pivot 0.5 to 0.9 units).

What a description should say for spine1 and spine2: "no own control; coupled to `hips` (0.5) and `chest` (0.5); the spine must be solved as a group". Yes, "pick one control per joint" is the wrong model for a Rigify spine. The right model is the measured linear map from control channels to joint rotations, fitted by least squares over the whole spine, with a stated residual. The frozen data already contain most of that map (the coupled list), but the score counts only the single best pick. For scoring, spine1 and spine2 on Rigify rigs should count as right when the coupled set is right (`A_or_coupled` in `score.py` gives Jack 21, Jill 19).

## 4. FK target and the IK route

Checked from `results\rep_base_*` and `results\switchdiff_*`:
- At default, flipping `IK_FK` alone makes 3 FK controls live and 3 IK controls dead per arm (legs 3 on, 4 off). FK controls sit in collections `Layer 9`, `Layer 15`, `FK`, all hidden; `hand_ik`, `foot_ik`, `upper_arm_ik_target`, `thigh_ik_target`, `foot_heel_ik` are in visible `Layer 8` / `Layer 14`. Holds.
- IK ends 4/4 (`hand_ik`, `foot_ik`), poles 4/4. But `hand_ik` qualifies on one translate axis only (local Y), so detection rests on one channel.
- `upper_arm_ik` "missed": its rotation is dead at default because `pole_vector` = 1 (pole on). Its loss costs nothing. `foot_heel_ik` is a foot-roll extra, redundant with `foot_ik` rotation for posing. Neither miss matters for DOF.
- In DOF terms the IK route covers the limbs: end (3 loc + 3 rot) + pole per limb, plus the visible `shoulder` and `toe`. Not enough on its own:
  - false ends must go: Jack `root` (moves 52 bones; it bends the arms because `torso_parent` = 0 lets the hands stay while the body moves), four tweaks; Jill `chest`, `head`, two tweaks. RA removes only `chest`/`head`.
  - a stretched target is invisible to the detector (section 2).
  - the IK targets' parent spaces (`IK_parent`, `pole_parent`, `torso_parent`) decide whether hands and feet stay when the body moves. The description has none of them (section 6), so a solver must pose body and limbs jointly, or in a known order.
- No solver was run, so "enough to drive the rig" is not shown for either route.

My view on the target: the rig ships in IK and an animator keeps working in IK. FK posing forces a mode change plus two hidden layers on. Both routes should be in the description; the measurement supports the IK route about as well as the FK route, once false ends and stretch are handled.

## 5. Rule RA, recomputed

Own code `code\ik_strength.py` (written from the rule's text; same chain rule as frozen, plus a second metric `rel` that ignores rigid swing). Results `results\ik_strength_*.json`.

At the default step (0.01 of height), nine rigs, saved shared data:
- False ends below 0.5: Rigify `chest` 0.11, Jill `chest` 0.28, `head` 0.34. Lowest real: sky `IK_hand.L`, `IK_hand_assistant.L/R` 0.68. Everything else 2.1 or more. Same as reported.
- The investigator's own code gives the same values (checked). The report's "`foot_ik` about 10" is wrong; it is 18.3 (Jack) / 18.7 (Jill). It changes nothing.
- RA applied (frozen order): Jill 18 -> 20, Jack 20, Rigify 18 (`results\ra_check.json`). Also on posed runs: Jack hips+0.5 19 -> 20, Jill neck+0.2 19 -> 20.

Step size (Jack/Jill from the investigator's `loc*` runs, sky rerun by me with `code\run_steps.py` at 0.005 / 0.01 / 0.02 / 0.05):

| loc step | sky weakest real (3 controls) | Jill `chest` / `head` (false) | Jack `hand_ik` | Jill `hand_ik` |
|---|---|---|---|---|
| 0.002 | | 0.31 / 0.40 | 18.5 | 16.9 |
| 0.005 | 1.36 | 0.30 / 0.38 | 15.4 | 13.3 |
| 0.01 (default) | **0.68** | 0.28 / 0.34 | 9.95 | 8.27 |
| 0.02 | **0.34** | 0.26 / 0.28 | 5.18 | 4.27 |
| 0.05 | **0.14** | **0.20 / 0.18** | 2.07 | 1.71 |

- The real limb ends fall roughly like 1/step (a near-straight limb bends by a nearly fixed amount, not in proportion to the nudge). Sky's weakest three fall exactly like 1/step. The false spine cases are almost flat.
- At step 0.02 sky's three real ends drop below 0.5 and are lost. At step 0.05 they are *below* Jill's false ones: no threshold separates the classes. "Strength" is not dimensionless in practice; 0.5 is a fit to the default step.
- Bent against straight (`results\ik_strength_poses.json`): `hand_ik` 9.95 at rest (elbow 10 deg), 8.0 straight, 6.5 at 78 deg, `foot_ik` 18.3 at rest, 6.1 at 82 deg. All far above 0.5. A stretched arm gives no detection at all, so RA never sees it.
- The weakest "real" end (sky `IK_hand.L`, 0.68) is itself odd: its mirror `IK_hand.R` is 14.4, and the left one is only found in switch state 1. The margin is set by one suspicious detection.

So RA holds where it was fitted (default step, rest or moderate poses). It is not a general rule.

## 6. Switches

Own probe `code\switch_diff.py`: a name-free finder by response difference. Each numeric custom property (39 per rig) is flipped alone, the full frozen nudge pass (610 responses) is rerun, responses compared with the default (tolerance 2% of a nudge). Results `results\switchdiff_bm_jack.json`, `switchdiff_bm_jill.json`, `switchdiff_FK_bm_jack.json` (same, with all four `IK_FK` = 1).

Effective switches at file default (Jack 20, Jill 19 props change some response):

| property (x4 = per limb) | frozen finder | effect measured here |
|---|---|---|
| `IK_FK` x4 | flipped | 49-57 responses, FK on / IK off |
| `neck_follow`, `head_follow` | flipped | 3 and 6 responses (`chest`, `neck`) |
| `pole_vector` x4 | **listed, judged "no effect", never flipped** | 27-41 responses, pole target goes dead |
| `IK_parent` x4, `pole_parent` x4 | **invisible** | 20-34 responses each |
| `torso_parent` | **invisible** | `root` responses; in FK state `root` goes from dead to live |
| `FK_limb_follow` x4 | flipped | none at default; 16-22 responses once `IK_FK` = 1 |
| `IK_Stretch` x4 | flipped | none at rest (only at full reach); 1 response on Jack's left arm |
| `rubber_tweak` x12 | invisible | none at rest |

- **New code error in the frozen measurer:** `_RE_INFL` collects drivers on constraint `influence|mute|enabled`, but `switch_effect` / `influences()` compare only `.influence`. A switch that toggles `mute` (Rigify `pole_vector`: mutes `IK` / `IK.001` on `MCH-forearm_ik`, `MCH-shin_ik`) is therefore always "no effect" and never flipped. The report repeats it as "no measured meaning". That is wrong: it decides whether the elbow/knee follows the pole or the IK chain rotation.
- Parent switches drive `constraints["SWITCH_PARENT"].targets[0].weight` (Armature constraint). The regex does not match `.targets[i].weight`.
- How much is missed: of the 19 switches that change responses at default, the frozen state 1 flips 6 (4 `IK_FK`, neck/head follow), plus 8 that do nothing at default. 13 of 19 are missed (4 by the mute bug, 9 invisible). In the FK state, `FK_limb_follow` matters and `pole_vector` / `IK_parent` / `pole_parent` stop mattering: the effective set depends on the mode.
- Can they be found generically: yes. The response-difference probe found all of them with no names and no driver parsing, about 1.5 s per property here (one pass of ~600 nudges). It has to be repeated per mode (default and after the mode switches), because some switches only act in one mode. Cheaper partial fixes: read `mute`/`enabled` in `influences()`, and add `targets[i].weight` to the regex.
- State 1 hazard confirmed: in the FK state `FK_limb_follow` changes 22 responses per arm, so a pose solved in "state 1" (all flips) is not the same pose when only `IK_FK` is set.

## 7. Hand corrections

No solver was run by anyone, so the counts are reasoning. With what I measured:
- FK route, rest pose: Jack 2 control choices (spine1, spine2) that have no right single answer, plus 1 switch correction (set only the four `IK_FK`, not the 14 of state 1; otherwise `FK_limb_follow`, `neck_follow`, `head_follow` are changed and the arm and neck poses differ). Jill 4 (2 with RA) plus the same switch correction. Even after correction, a spine target is reachable only to a residual of about a third (section 3).
- Hidden layers do not stop a solver, but the animator gets a posed rig whose live controls are hidden: 2 collection toggles for a usable result.
- The count changes with the pose the rig is measured in: Jack 2-3, Jill 3-4 (without RA) across the 11 poses I ran.
- IK route: false ends to remove (Jack 5, Jill 4; RA removes 2 of Jill's), plus the parent-space switches the description lacks.
- "Jack 2, Jill 4" is therefore a lower bound for the rest pose only.

## New things found

1. Proof of the Jack/Jill mechanism (zig-zag lean along the nudge axis) and two predictive flips that reproduce it in both directions.
2. A single control rotation (hips 29 deg, neck 11 deg) changes A strict by one joint on either rig.
3. Frozen-code error: mute-driven switches are found but always judged "no effect" (`influences()` reads only `.influence`).
4. `hand_ik` disappears from the IK list on a stretched arm (`IK_Stretch` = 1 is the default).
5. RA's threshold inverts between real and false cases at loc step 0.05.
6. The Rigify spine cannot reproduce an even three-joint bend with its visible controls (33% residual); one-control-per-joint cannot work there.
7. In Jack's FK state `root` moves nothing (torso detached, no IK targets in use).

## Not checked

- `guess.py` (not rerun).
- Rain, cartoon, MrBHead, doll, Mixamo: no pose sweep; I only recomputed RA strengths from their saved data. Sky only for the step study.
- No visual check, no UI panel (`rig_ui.py` disabled by `--disable-autoexec`).
- No solver, no round trip of a real pose.
- My "legStraight" run is mislabelled: `foot_ik`'s head is not at the ankle, so it bent the knee to 39 deg (Jack) / 60 deg (Jill). It is used only as a "bent" pose. Legs were never measured fully straight or stretched.
- The spine least-squares fit uses rotation channels only; tweak translations were not included.
- `IK_parent` / `pole_parent` were flipped to one alternative value each, not through every enum value.

## Files

`code\`: `sweep.py` (pose perturbation + frozen run), `repro_check.py`, `curv_sweep.py`, `score_sweep.py`, `spine_live.py`, `spine_report.py`, `spine_lsq.py`, `ik_strength.py`, `run_steps.py`, `switch_diff.py`; copies `measure_frozen.py`, `measure_v2.py`, `rigload.py`, `truth.py`, `score.py` (only `R` changed to this folder).
`results\`: `repro_check.json`, `curv*_bm_*.json`, `sw_*` + `score_sw.json`, `spine_*`, `ik_strength_*.json`, `loc*_sky*`, `ra_check.json`, `switchdiff_*.json`. `logs\`: Blender output of every run.
Commands: `./bf.sh <tag> code/sweep.py bm_jack sw base hipsP05=rot:hips:0:0.5 ...`; `./bf.sh <tag> code/curv_sweep.py bm_jill <out> hips 0 -0.8 -0.3 6`; `./bf.sh <tag> code/spine_live.py bm_jack <out>`; `./bf.sh <tag> code/switch_diff.py bm_jack <out> [set:upper_arm_parent.L:IK_FK=1 ...]`; `./bf.sh <tag> code/run_steps.py sky loc 0.005 0.01 0.02 0.05`; offline `python code/ik_strength.py <out> <tag:rig[:dir]> ...`, `python code/score_sweep.py sw`, `python code/spine_lsq.py`.
