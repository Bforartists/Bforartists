# Wooden doll: per-rig report (spike 7171, measuring a rig's controls)

Folder: `D:\bfa_spikes_work\7171-measure\per_rig\doll\`. Build: `bfa_build_windows_Release_x64_vc17_Release` (Blender 5.4 alpha, hash eee8ff2b189a), headless, `-b --factory-startup --disable-autoexec`, fresh `BLENDER_USER_RESOURCES` on D: per run (`bf.sh`). Shared `code\`, `results\`, `scripts\`, reports were only read. Nothing written on C: (the matplotlib font cache in `C:\Users\USER\.matplotlib` was already there and unchanged, checked by file dates). Anything I did not run is marked "not checked".

## 1. Reproduction (frozen v1 and v2): all numbers match

Rerun of `measure_frozen` on the doll, same `--extra` list as the first agent (`tmp\extra_doll.json`, copy of the shared one): `logs\runF.out.txt` -> `results\heldF_doll.json`. 54 tracked deform bones, 92 candidates, 549 evaluations, 0.2 s, hash unchanged. Same as `results\TABLES.md` row doll (549 evaluations, 54, 0.2 s). Without the extra list I get 561 evaluations and 53 bones (the extra list adds `elbow.R.001`). The response arrays of my run and of the shared `heldF_doll_resp.npz` were not compared byte by byte, but every score below matches.

| item | reported | my rerun | source |
|---|---|---|---|
| A strict, frozen | 17/22 | 17/22 (misses: hips, foot L/R, toe L/R) | `python code\score.py heldF doll` |
| truth control in the qualifying list | 22/22 | 22/22 | same |
| B (guess.py bones) frozen / guess only | 8 / 4 | 8 / 4 | same |
| body control, frozen | `waist`, truth `waist.001` second | same (`waist` 0.852 coverage, 57 bones moved; `waist.001` 0.926, 66) | `results\score_heldF_doll.json` |
| mirror, frozen: truth pairs found (pairs of the measured controls) | 7/8 (6) | 7/8 (6). Four of the 28 pairs v1 made are wrong (`foot.R`-`heelsider.L`, `heelsidel.R.001`-`foot.L`, `heelroll.R.001`-`heelsidel.L`, `heelroll.L`-`heelsider.R.001`) | `results\heldF_doll.json` |
| v2 A strict | 6/22 | 6/22 (16 misses, list in section 3) | `code\reanalyse.py measure_v2` -> `results\heldV2_doll.json` |
| v2 B / mirror | 5 / 8/8 (1) | 5 / 8/8 (1) | `results\score_heldV2_doll.json` |
| switches | 2 transform-channel switches detected, not measured | same: `Bone` LOC_X and `Bone.008` LOC_X read by drivers; `switch_flips` = 0, only state 0 exists | `meta.switches`, `meta.states` |

No difference found.

## 2. Truth audit

How I checked: the saved responses (`results\heldF_doll_resp.npz`, decoded with `code\resp_view.py`), a dump of the live rig (`code\dump_rig.py` -> `results\rigdump.json`: collections, hide, select, shape, locks, constraints, drivers), constraint probes with the switches moved (`code\probe_ik.py`), and large nudges (0.4 rad, 0.3 length) that measure the evaluated mesh as well (`code\live_audit.py`, `logs\live.out.txt`). Mesh: "Doll char", 20 032 vertices.

What an animator sees: all 92 bones have `hide` = False and `hide_select` = False. The two bone collections (Layer 1, Layer 2) are both visible. The file holds no action and no NLA (`rigdump.json`: `action` null, `actions` empty). So visibility, hide and actions do not separate any candidates on this rig. What does differ: custom shape. Shapes exist on the widget bones (`waist.001`, `chest`, `Head`, `shoulder.*`, all foot-roll bones, the finger controls); the deform bones `waist`, `body`, `neck`, `arm`, `forearm`, `palm`, `lap`, `leg`, `foot`, `Toe` have none and are drawn as plain octahedral bones. They are the controls: the truth takes them, and they rotate 3 of 3 axes at 1:1 about their own head.

Locks: only the 8 finger controls have locks (2 of 3 rotation axes, all location locked). All other bones are fully open.

### The 5 strict misses, with the verdict

| joint | truth | frozen pick | verdict | evidence |
|---|---|---|---|---|
| hips | `waist.001` | `waist` | **truth right, measurement wrong** | `waist.001` is the root of the whole armature (no parent), a box widget (Cube.002), not a deform bone, same head as `waist`. Both thighs (`lap.*`) are its children, not children of `waist`. Live test, translate 0.3: `waist.001` moves 100 % of the mesh, `waist` moves 78.4 % and leaves lap/leg/foot/toe vertices at 0 % moved (`logs\live.out.txt`). Rotate 0.4 rad about X: `waist.001` turns torso and legs (22.9 deg on lap, leg, body, chest, arm); `waist` turns the torso only (0.0 deg on lap and leg). `waist` is a valid spine-base control but not the hips. Data: nmoved 54 of 54 vs 46 of 54. It lost because the frozen order prefers the control that moves fewer bones. |
| foot L, R | `foot.L` / `foot.R` | `heelroll.L` / `heelroll.R.001` | **both valid, neither complete** (truth is also wrong for ankle flex) | `foot.L` and `foot.R` each carry an IK constraint that is always on (influence 1.0, no driver, tail pinned to `IKfoot.*`). At 0.4 rad, `foot.L` rotation about X and Z changes nothing (0.0 deg, 0 % mesh). Only about its own Y axis (along the bone, twist) it works: foot 22.9 deg, toe 22.2 deg. `heelroll.L` (plane widget, visible) flexes the foot about X (23.9 deg) and Z (27.4 deg), ratio 1.04 and 1.2 at 0.4 rad (1.12 and 1.21 at the 0.05 step), and nothing about Y (3.3 deg). So truth gives 1 of 3 axes, measured gives 2 of 3. A full FK foot needs both. |
| toe L, R | `Toe.L` / `toe.R` | `Bone.013` / `Bone.014` | **measurement right, truth wrong as a bending control** | `Toe.L` also has an always-on IK (to `IKtoe.*`, influence 1.0). It only twists about its own Y axis (22.9 deg at 0.4 rad). It cannot bend (X, Z: 0.0 deg). `Bone.013` (plane widget, child of `toeroll.L`) turns `Toe.L` 22.9 deg about X and Z at 1:1, nothing else moves. The solver's toe hinge is world X (`skel_doll_after.json` hinge toe = [1,0,0]); only `Bone.013` can drive it. |

### Sample of the hits (all 17 are in `results\audit_table.md`)

| joint | truth control | check | verdict |
|---|---|---|---|
| spine1 | `body` | 3 of 3 axes, own pivot 0.0 mm, rotates 45 bones. The shaped candidates `waist.001` and `waist` rotate it about a point 60 mm away | truth right |
| spine2 | `chest` | 3 of 3 axes, pivot 0, box shape | truth right |
| neck | `neck` | 3 of 3, moves 2 bones (neck, head). `chest` passes on 1 axis only | truth right |
| uarm L | `arm.L` | 3 of 3, pivot 0. `shoulder.L` passes with pivot 50.2 mm (rotation about the shoulder, the whole arm swings) | truth right |
| farm L | `forearm.L` | `forearm.L` is the short elbow bone (0.085 long) followed by the long `forearm.L.001` (0.485). The truth takes the elbow bone, which is the right hinge. `forearm.L.001` is the twist segment (rotates the palm on 1 axis). | truth right, `forearm.L.001` valid as a twist helper |
| hand L | `palm.L` | 3 of 3, pivot 0 | truth right |
| thigh/shin L | `lap.L` / `leg.L` | 3 of 3, pivot 0. FK posable in the default state because the leg IK influence is 0 (section 5) | truth right |
| clav L | `shoulder.L` | 3 of 3, pivot 0 | truth right |
| spine3 | none (free point) | the doll has only `waist, body, chest` between hips and neck; spine3 shares the bone `chest`. Fine as is. | truth right |

Right side checked the same way in `results\audit_table.md` (same results, names carry `.001`/`.002`). I did not rotate every truth control live; the others are checked from the 0.05 step data only.

## 3. Why custom-shape-first fails here, and the separating signal

Data: `results\v3_doll.json` (`analysis.fk[bone].allfeats`: every qualifying control with all ranking features; made by `code\build_feats.py` from the shared response data with `code\measure_v3.py`, which is `measure_v2.py` plus a feature dump; ranking unchanged).

**Why it fails.** Version 2 puts "has a custom shape" first. Twelve of its 16 misses are a shaped ancestor of the true control that still passes the 1:1 test:
- `waist.001` (box) beats `body` for spine1, and `lap`/`leg` for thigh and shin on both sides: it passes with its pivot 45 to 60 mm from the bone head (4 to 5 % of the height; the pass gate is 8 %).
- `chest` (box) beats `neck`: it passes on 1 of 3 axes only.
- `shoulder.L/R` (a mesh used as widget) beats `arm`, `forearm`, `palm` on both sides: pivot 50.2 mm for the upper arm; for forearm and palm it passes on 1 axis only (the T-pose arm lies along the rotation axis, so the pivot is 2 to 5 mm).
The other 4 misses (feet and toes) are the truth problem of section 2. The doll's true controls are unshaped deform bones; every shaped candidate that passes is a parent or a helper. On the cartoon the reverse holds: the helpers are the unshaped ones.

**Signal found (generic, no names).** A shaped parent passes only by accident of geometry. Two things in the response data show it:
1. The pass is partial: only some of the control's own open rotation axes turn the bone 1:1 about its head (`mixed` = 1). A real control for a joint works on all its open axes (`mixed` = 0: 3 of 3 here).
2. The pivot is not the bone's own head (> 1 % of the height), even though it is under the 8 % gate.

**Rule R.** Keep the first agent's ranking features, change the order to
`ik, carry, pivot, mixed, shape, dof, nmoved, nall, depth, state, pivotv, ratio`
(frozen was `ik,carry,pivot,dof,mixed,nmoved,nall,shape,...`; v2 was `shape,ik,carry,pivot,dof,mixed,...`). In words: first the carrying and exact-pivot tests, then full-axis before partial-axis, then the custom shape as tie-break, then the old specificity features. No name, no rig branch. Plus one body-control parameter: the coverage gate for "carries the whole body" goes from 0.90 to 0.95 of the best (body rule otherwise unchanged: fewest bones dragged among those).

**Offline scores on all nine rigs** (A strict, joints of 22; code `code\exp.py`, `exp5.py`; my harness reproduces the frozen 92 and v2 97 held-out sums exactly, `python code\exp.py`; raw `results\final_rule_table.json`):

| rig | frozen V0 | v2 shape-first V1 | rule R | R vs V0 | R vs V1 |
|---|---|---|---|---|---|
| sky | 21 | 21 | 21 | 0 | 0 |
| Rigify human | 18 | 18 | 18 | 0 | 0 |
| Mixamo | 22 | 22 | 22 | 0 | 0 |
| cartoon | 5 | 21 | 20 | +15 | -1 |
| Body Mechanics Jack | 20 | 20 | 20 | 0 | 0 |
| Body Mechanics Jill | 18 | 18 | 18 | 0 | 0 |
| MrBHead | 18 | 18 | 18 | 0 | 0 |
| doll | 17 | 6 | 18 | +1 | +12 |
| Rain | 14 | 14 | 14 | 0 | 0 |
| development 3 | 61 | 61 | 61 | | |
| held-out 6 (cartoon, Jack, Jill, MrB, doll, Rain) | 92 | 97 | **108** | +16 | +11 |
| all nine | 153 | 158 | **169** | +16 | +11 |

- No rig loses against the frozen order. The only loss against v2 is the cartoon, one joint: `spine2` (truth `ribs`; the shaped `ribs` has 1 of 3 axes in the states where its pivot is exact, so the unshaped `MCH-ribs.flex`, 3 of 3, wins). The cartoon `head` is wrong in R and in frozen but right in v2: its true `head` control pivots 42 to 83 mm off the bone head, so "exact pivot first" hurts it. That is a real limit of R, not noise.
- Body control with R (gate 0.95): right on 7 of 9 (frozen and v2: 6 of 9). Doll fixed (`waist.001`), nothing else changed; still wrong: sky (`torso_assistant`, three controls tie at 1.0 coverage), Rain (`MSTR-Hips` 0.995 beats `MSTR-Pelvis` 1.0). Gate sweep (`code\exp3.py`): 0.93 and 0.95 give 7/9; 0.97 and 0.98 lose MrBHead (`characterRoot`: bodyRoot covers 0.969, doll's `waist` 0.920, so the safe window is narrow); 1.0 fixes Rain and loses MrBHead. Mirror pairs, locks, A-in-qualifying are unchanged by R (it only reorders).
- Foot and toe on the doll stay "misses" under R for the truth reasons in section 2, so the doll is 18/22 strict, and 22 of 22 truth controls are in the list.
- Sensitivity (`code\exp4.py`, `results\perm_grid.json`): I tried all 720 orders of the six features ik, carry, pivot, mixed, shape, dof (the rest fixed). R is 4th of 720 (169); the best three score 171 (`carry,pivot,mixed,{ik,shape,dof}` with `ik` later; one more point on Jill); median 160. Orders with shape first: 120, mean 156.1, doll always 6. Orders with both `pivot` and `mixed` before `shape`: 240, mean 162.7, doll always 18; the other 480 average 159.3. So the structure (shape is not first; pivot and mixed come before it) is what matters, not R's exact order.
- Honesty on tuning: the rule was designed from the doll (and its interaction with the cartoon), and I looked at all nine rigs' scores while choosing among orders. The doll gain is therefore not an independent test. Gains on other rigs: none besides the cartoon, which was the rig that drove version 2. No rig outside the nine was run: not checked.

## 4. Deform bones without names (`code\label2.py`, `code\run_label.py`)

First agent's `label.py` on the doll: 16/22 (rerun, `results\label_heldF_doll.json`). The 6 misses and the cause (inputs: deform hierarchy plus rest geometry only; no response data and no mesh weights were needed for any fix; whether weights would add something: not checked):

| misses | cause | fix (name-free) |
|---|---|---|
| toe L, R (no label) | the lowest tail is the foot bone's tail, the toe bone lies at the same height, so the leg path ends one bone early | after picking the foot, follow the deform children down to the leaf farthest from the foot head |
| hand L, R labelled `forearm.L.001` / `forearm.R.002` | the 5 arm bones (shoulder, arm, forearm, forearm.001, palm) are merged to 4 by deleting the pair with the smallest angle; the palm (found correctly by its 3+ finger children) was deleted | never merge away the bone with 3+ deform children (the hand) |
| spine1 none, spine2 = `body` | only 2 bones between hips and neck; the labeller fills spine3 and spine2 and leaves spine1 empty. Convention of the truth: spine1 first, last joint shares the last bone | when fewer than 3 spine bones, fill from the bottom, last joint = last bone |
| (after the fixes) forearm R | straight T-pose arm, near-equal angles and lengths: merge picked `forearm.R.002` as forearm | choose the merge by segment length against anatomical proportions (clavicle : upper arm : forearm : hand = 0.25 : 1 : 0.9 : 0.35, minimise log deviation), plus: a short bone (< 25 % of the next) starts the next segment (the elbow piece `forearm.*` is 0.085 long) |

Result: doll 22/22 after all four fixes (toe alone 18, hand 17, spine 18, all three 21, plus length prior and short-bone rule 22). Over nine rigs (original / fixed): sky 7/7, Rigify 11/15, Mixamo 22/22, cartoon 1/1, Jack 10/16, Jill 10/18, MrB 17/20, doll 16/22, Rain 2/2; sum 96 -> 123, no rig worse (`python code\run_label.py`). The length prior and short-bone rule were made for the doll's last miss and are tuned on it (a hard-coded anatomical prior); the toe, hand and spine fixes helped other rigs without being made for them. Still bad on cartoon and Rain (1 and 2 of 22), not touched.

Whole chain B with these labels plus rule R (`code\exp5.py`): doll 18/22 (22 labels, the 4 foot/toe controls differ from truth). For comparison the frozen chain with `guess.py` bones: 8/22; v2: 5/22. On the other rigs the names-free chain is worse than `guess.py` in total (nine-rig sum 103 against 57 + 80 = 137 reported in the first report for the frozen chain; the doll, Mixamo and MrBHead are the rigs where labels work). So: names-free labelling is good enough on this rig after the fixes, not a general replacement.

## 5. Rest of the rig

**Legs (file default).** Leg controls: `lap.L`/`leg.L` (FK deform bones, unshaped) carry IK constraints whose influence is driven. `lap.L`: IK to `kneetarget.L`, chain 1 (aims the thigh at a knee target). `leg.L`: IK to `Bone.004`, chain 2 (ankle target), pole `Bone.005` which does not exist in the file. `Bone.004` hangs below `footroll.L` in the foot-roll hierarchy (`footcontrol.L` > `heelsider.L` > `heelsidel.L` > `heelroll.L` > `toeroll.L` > `footroll.L` > `Bone.004`). `foot.L` and `Toe.L`: IK chain 1 to `IKfoot.L` / `IKtoe.L` with influence 1.0 fixed, no driver, use_tail on, use_rotation off. Source: `results\rigdump.json`, `logs\probe.out.txt`.
- Default state: IK influence of lap/leg is 0.0 (evaluated, `EVALINFL` in the probe log), so thigh and shin are free FK. They rotate 3 of 3 axes at 1:1 about their own head. Foot and toe are not free: only their own-axis twist survives (section 2). Ankle flex and toe bend come from `heelroll.*` / `toeroll.*` / `Bone.013/014` / `footcontrol.*`.
- IK state measured by me: I set both switches to 1 and ran the frozen measurer (`code\run_measure_state.py`, `results\stateIK_doll.json`, 527 evaluations, hash unchanged). Found as IK ends: `footcontrol.*`, `heelsider.*`, `heelsidel.*` (as parents of the target), `Bone.004` / `Bone.007` (the ankle targets). Not found: the arm IK (`handIK.L`), because the arm is straight in the rest pose, so the "opposite senses" test rejects it (same cause as in the cartoon). Strict A in this state: 17/22, misses hips, shin L/R, toe L/R (`results\score_stateIK_doll.json`). With IK on, FK thigh/shin only turn their own two bones; the foot stays pinned (live test, `logs\live.out.txt`: `lap.L` rotation moves the thigh and shin, foot 0.0 deg).

**The two switches (transform-channel).** Both are a slider bone that slides along its own X (local location X), confined to 0..1 by a LIMIT_LOCATION constraint (x 0..1, y and z fixed 0). Driver type is AVERAGE on `TRANSFORMS` LOC_X local space; the stored expression `var + 1.0` is ignored by that type. Verified by moving them: evaluated influence = loc x for 0, 0.5, 1 (0, 0.5, 1) and 0 for -1, 1 for 2 (`logs\probe.out.txt`).
- `Bone` (label mesh `Text.001`: the word "arm", "FK" on the left, "IK" on the right, drawn from the mesh in `results\text_labels.png`): drives the IK influence of `arm.L` and `forearm.L` only. 0 = FK, 1 = IK. Default 0 = FK.
- `Bone.008` (label `Text.000` "leg", same FK/IK frame): drives `lap.L`, `leg.L`, `lap.R.001`, `leg.R.001`. 0 = FK, 1 = IK. Default 0 = FK.
- Right arm: `arm.R.001` has an IK constraint with influence 0.0 and no driver, `forearm.R.001` has none, `handIK.R.001` and `elbow.R.001` exist as dead targets. So the right arm is FK only; the "arm" switch does nothing for it.
- The first agent's measurer detected both but never flipped them (only state 0 exists in its data); I measured the IK state by setting them by hand in a wrapper.

**Couplings.** Eight finger-curl controls (`finger1..4ctrl` on each hand, 2 of 3 rotation axes locked): each drives its finger's 3 joints by a local COPY_ROTATION chain (401 from the control, 402 from 401, 403 from 402). Measured: each control turns the three joints by 1x, 2x, 3x in the world frame (cumulative), and the measurer lists them as "coupled, ratio 3.0" on the tip joint (`results\heldF_doll.json`, 8 of 8 found). It does not report the per-joint 1:1:1 relation. Fingers are not among the 22 joints.

**Mirror pairs.** v2 makes 27 pairs, none wrong by my name-based check; the controls with live response and no partner: central bones (correct), `handIK.R.001`, `elbow.R.001` (their L twins are dead by default), `heelsider.L/R.001` (identical response to `heelsidel`, left unpaired), `Bone`, `Bone.008`. With rule R's picks all 8 limb joints get a recognised pair (clav, uarm, farm, hand, thigh, shin, foot `heelroll`, toe `Bone.013/014`). v1: 4 wrong pairs of 28. The axis map between mirrored controls was declared unreliable by the first agent; not checked here.

**Does loading data blocks instead of the whole file matter?** What I could check: the file `woodendoll-...blend` and its older backup `.blend1` both fail to open whole ("Corrupt .blend", `logs\dump.out.txt`, `logs\runB1.out.txt`). So a whole-file run is not available at all (not checked). I measured the `.blend1` data blocks too: all four response arrays are identical to the current file (max difference 0.0, 383 x 54 evaluations), controls identical. The data-block load brought 27 objects, the armature, the mesh with its Armature modifier, 6 drivers, constraints, bone collections (both visible), custom shapes. Lost or unchecked: scene settings, view-layer and collection visibility (loaded objects are linked to the scene collection), workspaces, and the stored `hash_before` differs between the two files (cause not looked into; responses equal). The mesh also has a Geometry Nodes modifier; its evaluated vertex count equals the stored count (20 032), so it does not change the topology; whether it moves vertices: not checked. Nothing I found changes a bone response.

## 6. Would the solver work from this?

Question: is the measured description, as it is, enough to pose the rig in FK, and how many hand corrections?

Counting rule: "differs from truth" = strict miss. "must be corrected" = the pick would not pose the joint, checked in section 2 and `code\live_audit.py`.

| version | differs from truth | must be corrected by hand | what |
|---|---|---|---|
| frozen v1 | 5 (hips, foot L/R, toe L/R) | **1** (hips: `waist` leaves the legs behind, needs `waist.001`) | Foot and toe picks (`heelroll`, `Bone.013/014`) pose the ankle and toe, better than the truth's `foot`/`Toe`, which only twist. The foot loses its Y twist (add `foot.L` for that axis) and `heelroll` has ratio 1.12/1.21, so the solver must use the measured ratio. Spine, neck, arms, legs, head, clavicles: 16 of 22 right and usable. Bones: with `guess.py` bones (lap = thigh, leg = shin, palm = hand wrong) chain B is 8/22, so the bone choice must be corrected on up to 14 joints; with names-free labels (after my fixes) 0 hand corrections on bones. |
| v2 | 16 | **12** | `shoulder.*` picked for upper arm, forearm, hand (6 joints) rotates the whole arm about the shoulder: wrong. `waist.001` picked for spine1, thigh, shin (5 joints) wrong. `chest` for neck wrong. Hips right. Feet and toes as in v1 (not corrections). |
| rule R | 4 (foot L/R, toe L/R) | **0** by the counting above, with the two caveats of the foot (missing Y twist, ratio) | body control `waist.001` right. |

The solver also needs the leg and arm IK switches off (default) and must know the foot and toe are IK-pinned: a measured description that lists only "control X turns bone Y" would still hand the solver `foot.L`/`Toe.L` if it took the truth, and the solver would silently get no motion from them. The measurer does expose this: the truth controls pass only on 1 of 3 axes (`mixed` = 1, `nchan` = 1).

## 7. Weak spots of my own work

- Rule R and the labelling fixes were designed on this rig and checked on the other eight offline, with the doll's own result in the sum; 8 independent rigs at best (Jack and Jill are one rig). The 720-order table shows the structure is robust, but the exact gain is not an independent measurement.
- Body gate 0.95: the safe window is 0.93 to 0.96 (doll 0.920, MrBHead bodyRoot 0.969). Thin.
- Foot and toe "misses" depend on my reading that an always-on IK pin makes `foot.L`/`Toe.L` unusable for flexing. Evidence: 0.05 and 0.4 rad nudges, mesh moved 0 %. The truth from the earlier spike may have been defined for a state or a use I did not see.
- Only the left leg and left arm were live-tested at 0.4 rad; the right side from the 0.05 step data only. Only default state and the all-IK state were measured; no per-limb mixed states.
- `foot` ratio 1.12 vs 1.04 at the two steps: the 1:1 test is close to its 0.8-1.25 band here; nothing checked on a finer sweep.
- The whole-file open failed for both files, so I cannot say what whole-file loading would change; backup and current agree.
- Not checked: rotating every truth control live; Geometry Nodes modifier effect on vertices; the weights as a labelling input; the effect of rule R on rigs outside the nine; the `hash_before` difference between current file and `.blend1`.
- "Hips = control that carries both labelled thighs" (a joint-level test using the labels) would be a principled alternative to the shape tie-break that decides `waist.001` against `waist` under rule R. Not implemented, not tested.

## Files

`RIG_REPORT.md` (this). `bf.sh` (headless runner). `code\`: copies of the shared code (unchanged except paths in `run_measure.py`, `score.py`, `variants.py`, `reanalyse.py`, `label.py`, `rigload.py` +`doll1`), and mine: `measure_v3.py` (v2 plus feature dump), `score_mem.py`, `build_feats.py`, `exp.py`, `exp1..5.py`, `label2.py`, `run_label.py`, `dump_rig.py`, `dump_text.py`, `probe_ik.py`, `live_audit.py`, `run_measure_state.py`, `resp_view.py`, `audit_table.py`. `results\`: `heldF_doll*.json/npz` (reruns), `heldV2_doll.json`, `v3_*.json` (features of all nine rigs, built from the shared response data), `final_rule_table.json`, `perm_grid.json`, `audit_table.md`, `rigdump.json`, `stateIK_doll*`, `label_heldF_doll.json`, `text_labels.png`. `logs\`: stdout/stderr of every run.
