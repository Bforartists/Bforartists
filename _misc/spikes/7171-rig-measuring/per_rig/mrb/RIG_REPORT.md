# MrBHead: per-rig report (spike 7171)

Work folder: `D:\bfa_spikes_work\7171-measure\per_rig\mrb\`. Build `bfa_build_windows_Release_x64_vc17_Release`, headless, fresh `BLENDER_USER_RESOURCES` on D: per run (`bf.sh`). Rig: `D:\LIBRARY\RIGS\MrBHead-CC0.blend`, loaded as data blocks (`code\rigload.py`). Shared `code\`, `results\`, `scripts\` were only read, never changed. Anything I did not run is marked **not checked**.

## 1. Reproduction

I reran `measure_frozen.py` on the rig (`results\repF_mrb.json`, `_resp.npz`, log `logs\rep_mrb.out.txt`: 65 weighted deform bones, 121 candidates, 567 evaluations, hash unchanged).

- The new `analysis` block equals the saved `D:\...\results\heldF_mrb.json` analysis, key by key (Python `==` is True). No difference.
- Scored with `code\score.py` (copy, `results\score_repF_mrb.json`): A strict 18, truth in qualifying list 20, A or coupled 20, B 16, guess-only 18, body control `bodyRoot` (right), mirror pairs 5 of 8 (truth pairs found). All as reported.
- Switches: 4 transform-channel switches detected (`meta.switches`), 0 flipped (`switch_flips` = 0). As reported.
- `hide_meshes` and the rest unchanged. A variant that calls `update_tag()` after each restore (`code\measure_fixtag.py`, `results\fixF_mrb*`) gives arrays identical to the frozen run (max difference 0.0).

## 2. Truth audit

Tools: `code\dump_rig.py` -> `results\rigdump.json` (flags, collections, locks, constraints, drivers); `code\live_audit.py` -> `results\live_audit.json` (live rotation of truth and measured control at 0.05, 0.3, 0.8 rad on every unlocked axis, per-bone world and parent-relative angle).

Facts about the rig (rigdump.json): 4 bone collections; Layer 1 (`root`, `characterRoot`), Layer 2 (58 bones, all animator controls) and Layer 3 (face) are visible; Layer 4 (55 bones: `upperSpine`, `upperNeck`, IK chains, finger IK) is hidden. No bone has `hide` or `hide_select` set. File has **0 actions** and no animation data, so "does it sit in an action" has no answer here.

Key structure: `upperSpine` and `upperNeck` are in the hidden layer, have all three rotations locked and no custom shape, and a Copy Rotation (local, replace, influence 1) from `lowerSpine` / `lowerNeck`. `head` has Copy Rotation from `upperNeck` at influence 0.5. So the animator has one spine control, one neck control and one head control.

| joint | truth control | frozen measured | verdict | evidence |
|---|---|---|---|---|
| hips | hips | hips | truth right, hit | live: 1.00 at 0.05 and 0.3 rad on 3 axes |
| spine1 | lowerSpine | bodyRoot | **truth right**; measured is a valid but different action | `bodyRoot` also turns `lowerSpine` 1:1 about the same pivot (0 mm), but it moves 63 bones incl. hips and legs (9 outside the spine subtree); `lowerSpine` moves exactly its own 54. Both visible, both shaped, 3 axes. An animator bends the spine with `lowerSpine`, tilts the whole body with `bodyRoot` |
| spine2 | lowerSpine (indirect) | root | **truth right, measurement wrong** | `upperSpine` is locked and hidden. `lowerSpine` turns the spine2 joint by 1.00 relative to its parent (live, `E3`/`E2`). `root` has only Z free, turns the whole character, relative rotation of the joint 0.00 |
| spine3 | none (shares `upperSpine`) | none | truth right (free point) | no own bone |
| neck | lowerNeck | root | **truth right, measurement wrong** | same as spine2: `root` relative 0.00; `lowerNeck` 1.00 |
| head | head | root | **truth right, measurement wrong** | `head` is visible, shaped, 3 axes, joint gain 0.50 (see section 3) |
| clav L/R, uarm, farm, hand, thigh, shin, foot, toe (14 joints) | own bone | same | truth right, hits | all in Layer 2, shaped, rotation unlocked (toes 1 axis). Live-tested: clav L, uarm L, foot R, toe L, hand R (1.00 at both amplitudes). The other 9 checked from flags only |

Counts: truth right on 22 of 22 (spine3 is a convention, not a measurement). Measurement right on 18; of the 4 misses, 1 is "valid other action" (spine1), 3 are wrong. I found nothing wrong in the truth table for this rig.

Small facts that matter for a solver: both clavicles have a Limit Rotation of +-20 degrees (0.349 rad, dump); `R_legIK_FKSwitch` drives a constraint path `pose.bones["R_foot"].constraints["Limit Rotation"]` that does not exist (the constraint is on `R_footIK`): a dangling driver, harmless for FK.

### Why the true control fails the test on two joints

The test asks for a 1:1 world rotation of the bone about its own head (`measure_frozen.py` `analyse`: ratio 0.8 to 1.25, pivot within 8 % of height).
- spine2 (bone `upperSpine`): `lowerSpine` turns it at world ratio 2.00 (own rotation plus the copied one) about `lowerSpine`'s head, 90 mm away. Fails ratio. Parent-relative it is 1.00.
- head: the control gives world ratio 0.50 (influence 0.5 Copy Rotation). Fails ratio.
Also `lowerSpine` and `lowerNeck` were flagged "does not carry its children" (children rotate at 2x), so the rule `carry` pushed them below the roots on spine1 and neck. Both cause the 4 misses. (`results\explore2.txt`.)

### Why B (16) is below the name guesser (18)

`results\guess_mrb.json`: the guesser's own controls are right for spine1, neck and head (by name); B replaces them with the measured ones, which are wrong (`bodyRoot`, `root`, `root`): -3. B gains 1 on spine3 (measured "none" = truth). 18 - 3 + 1 = 16. The guesser misses both clavicles and spine2 bone, so B can never exceed 19 here. Per joint table: output of `score.py` (reproduced in my session; `results\score_repF_mrb.json`).

## 3. Couplings and ratios

Live (`results\live_audit.json`, `E2`, amplitude 0.3 rad, axis X; the same at 0.05 and on axes Y, Z): rotation per degree of control, world / parent-relative.

| control turned | lowerSpine | upperSpine | lowerNeck | upperNeck | head |
|---|---|---|---|---|---|
| lowerSpine | 1.0 / 1.0 | 2.0 / **1.0** | 2.0 / 0 | 2.0 / 0 | 2.0 / 0 |
| lowerNeck | 0 | 0 | 1.0 / 1.0 | 2.0 / 1.0 | 2.5 / **0.5** |
| head | 0 | 0 | 0 | 0 | 0.5 / **0.5** |

- The 2.00 is a world number. The joint itself (upperSpine relative to lowerSpine) turns 1.00 per degree. So `lowerSpine` drives two joints, spine1 and spine2, with the same angle (a tied pair). Total chest rotation is 2x the control.
- The 0.5 is real: the head joint turns 0.5 degree per degree of the `head` control and 0.5 per degree of `lowerNeck` (the neck's full 2.5 in world = 1 + 1 + 0.5). To reach a head angle h, a solver must send 2h to `head` if the neck is not used.
- Does the measured description state it usably? Frozen: only as a "coupled" entry with world ratio and a 90 mm pivot for spine2 and as ratio 0.5 for head (`analysis.fk.upperSpine.coupled`, `...head.coupled`). It is listed, never ranked, and the 2.00 reads as "twice", not "tied 1:1". Not enough as is. With a parent-relative test (section 5) it reads: upperSpine <- lowerSpine ratio 1.00, head <- head ratio 0.50 and head <- lowerNeck 0.50.
- The 1:1 test does wrongly reject a right control at another ratio: yes, both cases above. It is the only reason the true control is missing from the qualifying list on 2 joints.
- Linear: ratios at 0.05 and 0.3 rad are identical (head 0.50, spine 2.00). Beyond 0.3 rad: only 0.8 tested on 3 axes of the audit pairs; not examined for the coupling rows.

## 4. Transform-channel switches (measured)

Files: `results\live_audit.json` `E1` (driver curves and a scan), `results\live_switch.json` (states with all controls), `results\xfF_mrb.json` (measurer extension), `code\live_fkdead.py` output (in `logs\fkd.out.txt`).

| switch bone | channel | range (Limit Location constraint) | default | driven | influence rule |
|---|---|---|---|---|---|
| `L_legIK_FKSwitch` | location X | -0.1 .. 0 | 0 | L thigh, shin, foot, toe Copy Rotation (4 drivers) | influence = -10 x (clamped 0..1) |
| `R_legIK_FKSwitch` | location X | 0 .. 0.1 | 0 | R thigh, shin, foot, toe Copy Rotation + the dangling Limit Rotation path (5) | +10 x |
| `L_armIK_FKSwitch` | location Z | 0 .. 0.1 | 0 | L arm, forearm, hand (3) | +10 z |
| `R_armIK_FKSwitch` | location Z | 0 .. 0.1 | 0 | R arm, forearm, hand (3) | +10 z |

- Driver variable: "Transform channel, local space". Expression ignored (type Average), a Generator modifier gives the +-10 slope. The scan confirms influence 0, .25, .5, .75, 1.0 along the range.
- State 0 (default, all four at 0): influence 0 = **FK**. FK controls live (L thigh turns 4 bones at 0.1 rad / 0.1 rad), IK controls (`L_footCont`, `L_handIK`, poles) dead (angle 0.000).
- State 1 (switch at the far end of its range): influence 1 = **IK**. FK controls dead (0.004 rad = IK solver residue, not 0.1), `L_footCont` loc Z turns thigh 0.32 and shin 0.37 rad, `L_handIK` turns arm 0.14 rad.
- In between it blends linearly: at half range the FK thigh response is 0.05 of 0.1 (`logs\fkd.out.txt`).
- Rest pose differs between states: legs 0.043 rad (2.5 degrees) and 6 mm at rest, arms 1e-5 rad (`live_switch.json`).
- Could a generic measurer treat them like property switches? Yes, with about 25 lines (`code\measure_xf.py`): read the driver variable's bone and channel, take the alternative value from the bone's Limit Location range (else +-0.1), write it like a property. Run: 4 of 4 flips change influences 0 -> 1 (`xfF_mrb.json meta.switches`), 1349 evaluations, 1.0 s, hash unchanged. It then finds the limb IK controls the frozen run could not see: `L_footCont`, `R_footCont` (IK end, ratio 0.98), `L_legPV`, `R_legPV`, `L_armPV`, `R_armPV` (poles), `R_legIK_target`. **Not found: `L_handIK`, `R_handIK`** (2-bone arm chain; cause not isolated). Frozen run: IK controls found = tongue/jaw only (`analysis.ik_candidates`), 0 of the limb ones.
- Two traps found while doing this: (1) the "live" test (moved > 2e-5 rad) is useless in IK states, because the IK solver leaves up to 4e-3 rad residue on every limb bone, so dead FK controls look live (`live_switch.json` `diff.became_dead` is empty). Use a threshold relative to the nudge. (2) After a switch bone is nudged and restored, the evaluated pose keeps a stale offset (7e-4 rad arm, 8e-5 rad leg) until `rig.update_tag()` (`code\live_drift.py`, `logs\drift.out.txt`). Only the three listed bones showed it.

## 5. Separating signal and ranking rule

What the data say (`results\explore2.txt`, all nine rigs): in every miss the right control and the wrong one pass the same test. On MrBHead the wrong ones are ancestors (`root`, `bodyRoot`, `characterRoot`). Three things separate them without names:

1. Parent-relative response. Rotation of the bone minus rotation of its deform parent (first order). An ancestor rotates bone and parent equally, so its relative rotation is 0 (`root`: 0.00 live). The control that owns the joint keeps 1.0 (spine2 via `lowerSpine`) or its gain (head 0.50). It also turns coupling into a readable ratio. A control qualifies if it passes the old absolute test **or** the relative one (ratio 0.4 to 2.5). The "or" matters: relative-only loses 4 Rigify joints because the deform parent there is a twin that moves with the bone (`DEF-shoulder` under `ORG-shoulder`; `code\dbg_sh.py`).
2. "Children follow in the same sense" instead of "children rotate rigidly with the bone" (`carry2`: at least half of the subtree bones rotate with a projection of at least half of the bone's rotation). Coupled spines break the rigid test.
3. Custom shape and "every unlocked axis works" (`mixed`) as animator-facing flags, placed **after** the pivot test and before the moved-bone counts.

Rule (no rig or bone names), `code\mine_base.py` (v2 copy with options):
- qualify: absolute 1:1 about own head **or** parent-relative 0.4..2.5 about own head;
- sort by: `carry2`, `pivot` (<= 1 % of height), `mixed`, `shape`, `ik`, `dof` (more free axes), `nmoved`, `nall`, `depth`, `state`, pivot value, |ratio-1|. The old rigid `carry` is dropped.

How I got it (be careful, this is tuned on the same data): an exhaustive search of every ordering of up to 4 of 17 features (78 660 orders, `code\search.py`) found `carry2, pivot, mixed, shape` first. A leave-one-rig-out check (pick the best order on 8 rigs, score the 9th; `results\loo.txt`) picked exactly those four features for 6 of 9 rigs (the other 3 picked a one-word variant: `dof` instead of `mixed`, or the old `carry`) and scored 166 of 198, against 176 in-sample. The tail (dropping the old `carry`, +2: MrBHead +1, Rain +1) I chose after seeing MrBHead's last miss, so it has **no** held-out check.

End-to-end score (A strict, 22 joints per rig; `code\final_eval.py` -> `results\final_eval.json`; V0 = frozen order re-run in the same code, which reproduces the frozen 153 / 92 / 61, B 137, body 6):

| rig | frozen V0 | rule | gained | lost | truth in list (V0 -> rule) | B (V0 -> rule) |
|---|---|---|---|---|---|---|
| sky | 21 | 21 | - | - | 22 -> 22 | 21 -> 21 |
| Rigify human | 18 | 18 | - | - | 20 -> 20 | 18 -> 18 |
| Mixamo | 22 | 22 | - | - | 22 -> 22 | 18 -> 18 |
| cartoon | 5 | 20 | 15 joints | none | 22 -> 22 | 4 -> 19 |
| Body Mech. Jack | 20 | 21 | spine2 | none | 21 -> 22 | 20 -> 21 |
| Body Mech. Jill | 18 | 21 | spine2, spine3, head | none | 21 -> 22 | 18 -> 21 |
| **MrBHead** | 18 | **22** | spine1, spine2, neck, head | none | 20 -> 22 | 16 -> 19 |
| wooden doll | 17 | 18 | hips | none | 22 -> 22 | 8 -> 9 |
| Rain | 14 | 15 | spine2 | none | 19 -> 22 | 14 -> 15 |
| **sum** | **153** | **178** | | none | 189 -> 196 | 137 -> 161 |

Development rigs 61 -> 61, six held-out rigs 92 -> 117. Body control: 6 of 9 before and after (not touched). For comparison on the same code: shape-first order gives 158 on the same code (`code\hand.py` order V1, table `base`), and the ordering change alone without the relative test gives 173 (MrBHead 20, Jack 20, Jill 20, Rain 14), so the relative test is worth +5 (MrBHead +2, Jack +1, Jill +1, Rain +1).

Sensitivity (`results\sensitivity.txt`): `carry2` fraction 0.3, 0.5, 0.7 all 178; 0.9 gives 176. Relative band 0.25..4 gives 178, 0.5..2.0 gives 174 (loses `head`).

Still missed under the rule: sky hips (truth `torso`), Rigify hips and spine joints (truth conventions), Jack/Jill spine1 (truth `hips`), cartoon spine2 and head, doll foot and toe (4), Rain 7 (`FK-*` against child helpers). The rule does not address them.

## 6. The rest

- **Body control**: `bodyRoot` first, `characterRoot` and `root` next (`analysis.body_ranking`). Right. `bodyRoot` moves 104 rig bones, `characterRoot` 129, `root` 133, and in the all-IK state `bodyRoot` carries only 38 % rigidly (the IK feet stay), which is what an animator wants of a "body" control. Hips location is locked, so `hips` cannot translate.
- **IK controls**: frozen finds only tongue/jaw. With the switch extension, legs and poles are found, hands not (section 4).
- **Mirror pairs, 5 of 8** (frozen v1; v2 re-analysis gives 6; `code` snippet in session, same logic as `_mirror`): found uarm, farm, hand, foot, toe. Missing: (a) **clavicle**: both clavicle heads are 18 mm from the centre line, and `_mirror` skips any control within 2 % of height (35 mm) of the axis as "a centre control", so it never pairs them (move sets are identical: 16 bones each). (b) **thigh**: `R_thigh` axis X moves the L leg too (8 bones against 4), so the Jaccard falls to 0.5 (< 0.8). I could not reproduce that leak when nudging `R_thigh` alone (`code\live_rthigh.py`), and `update_tag` did not change the saved data; cause open. (c) **shin** in v1 only: paired with the opposite switch bone (same move set); v2's nearest-head rule fixes it. Why not 8: clavicle (fixed gate), thigh (leak), shin (v1 rule). The extra pairs found (switch bones, eye controls, finger controls) are right.
- **Data blocks instead of the whole file** (`code\live_blocks.py`, `logs\blocks.out.txt`): the file has 1 armature, 123 objects, 31 meshes, 0 actions, 0 texts (no rig script), 1 scene with metric units, scale 1.0, 24 fps, same as the factory scene. Weights, bone collections, custom shapes, constraints and drivers are on the objects and came along (rigdump shows them). Lost: workspaces, view-layer hide flags, the second scene. For the measurement nothing that I can name matters. **Not checked**: that the whole file would give identical numbers (cannot be opened).

## 7. Would the solver work from this?

- Frozen description, as is: **no, not for the spine and head**. 4 joints would get the wrong control (spine1 `bodyRoot`, spine2 `root`, neck `root`, head `root`). A solver would tilt or spin the whole character instead of bending the spine. Hand corrections needed: 4 FK controls. Also, if it needs mirror pairs: 3 (clavicle, thigh, shin) hand entries. Limb FK controls (14) and hips are right and the default state is FK, so the arms and legs pose correctly. Head gain 0.5 would be ignored unless the coupled entry is read: the head would reach half the requested angle.
- With the rule: 22 of 22 controls right, 0 hand corrections for the FK controls. Still needed from the solver, not from the user: (a) accept a gain (head 0.5, spine2 tied to spine1 at 1:1 through one control); (b) know that spine1 and spine2 cannot be set independently (a missing degree of freedom, one angle for two joints); (c) clavicle +-20 degree limits are not in the description (the measurer reports locks only). Mirror: 2 hand entries (clavicle, thigh) unless the two fixes above are made.
- For IK posing (not asked, but the description is empty): with the extension, feet and legs poles are right, hands are missing (2 hand IK controls by hand) and the 4 switches (bone, axis, FK value 0, IK value +-0.1) are in the data.

## 8. Weak spots in my own work

- One rig, with a truth table I did not re-derive. The rule is tuned on nine rigs, two of which (Jack, Jill) are the same rig, and the search was over 78 660 orders; the LOO number (166) is the honest estimate for the 4-feature form, the 178 contains my hand-picked tail. The `carry2` threshold is insensitive (0.3 to 0.7), the relative band is not (0.5..2.0 loses 4).
- Relative response uses the tracked deform parent; with twin parents (Rigify shoulder) it gives nothing, and I only protected against loss by the "or". Rigs with deform parents farther up than the true control chain are not examined.
- Live audit is 10 joints x 3 amplitudes, not all 22; nonlinear behaviour past 0.8 rad is not examined. "What an animator would grab" is judged from flags (collection, shape, locks), not from a person.
- Switch extension validated on this rig only; hands not found, cause not isolated. The "stale driver" offset and the R_thigh leak are described, not explained.
- B for the rule uses `guess_<rig>.json` from the first agent, not re-run.
- Mirror numbers are from my reading of the shared `_mirror`; no corrected version was run.
- Not checked: the animator-facing effect of Limit Rotation on the clavicle on solver output; full-file open; any rig other than the nine.

## Files (all under `per_rig\mrb\`)

`code\`: `run_measure.py` (writes into my results), `score.py` (accepts in-memory results), `mine_base.py` (rule options), `harness.py`, `build_table.py`, `orders.py`, `search.py`, `loo.py`, `final_eval.py`, `final_rule.py`, `sens.py`, `show_rig.py`, `explore*.py`, `dump_rig.py`, `live_audit.py`, `live_switch.py`, `live_fkdead.py`, `live_drift.py`, `live_rthigh.py`, `live_blocks.py`, `measure_fixtag.py`, `measure_xf.py`. `results\`: `repF_mrb*`, `fixF_mrb*`, `xfF_mrb*`, `rigdump.json`, `live_audit.json`, `live_switch.json`, `final_eval.json`, `final_rule_perjoint.txt`, `loo.txt`, `sensitivity.txt`, `explore2.txt`, `search_*.pkl`, `table_*.pkl`. `logs\`: one stdout/stderr pair per run. `bf.sh`: launcher.
