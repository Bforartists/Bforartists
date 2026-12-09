# Review of the cartoon per-rig investigation (spike 7171)

Reviewer folder: `D:\bfa_spikes_work\7171-measure\per_rig\cartoon\review\`. Same build (Blender 5.4 alpha eee8ff2b189a), headless, `-b --factory-startup --disable-autoexec`, fresh `BLENDER_USER_RESOURCES` per run under `review\tmp`, one instance at a time (`bf.sh`). Nothing written on C:, nothing changed outside this folder, library files opened only.

My own code: `code\extract.py` (feature dump from the shared saved data, through an unchanged-ranking copy of `measure_v2.analyse`), `code\rk.py` (my own ranking and scoring engine; truth and truth-bone mapping imported read-only from the shared code), `compare.py`, `loo.py`, `loo_named.py`, `scenarios.py`, `keyed.py`, `keyed_late.py`, `headfix.py`, `shallow.py`, `ikchain.py`, and two live scripts `probe_rig.py` (all nine rigs) and `live_cartoon.py`. Outputs in `results\`, logs in `logs\`.

Sanity: my engine reproduces the shared frozen and v2 picks on every tracked bone of all nine rigs (0 differences, `logs\extract.out.txt`) and the shared totals (frozen 153, v2 158).

## Verdicts

| # | claim | verdict |
|---|---|---|
| 1 | reproduction, bit-identical, "109" = 13-15 distinct | **holds** |
| 2 | truth wrong on 0 of 22; frozen picks are MCH helpers and DEF bones | **holds** (for the FK truth) |
| 3 | cartoon rule 169, nothing lost | **numbers hold; the reading is wrong.** The visibility half never separates a control from a helper in this data. Not robust to session state. |
| 4 | FK controls dead, hidden, not keyed; 9 of 21 keyed | **facts hold.** "Keyed" fails as a ranking signal. |
| 5 | flat deform tree is the cause; geometric chain works on cartoon, breaks Rain | **holds.** A constraint-based chain works on both. |
| 6 | switch mapping, state 1 flips all 14 | **holds live** |
| 7 | head is a real limit of pivot ranking | **partly wrong.** A principled fix exists (mixed before pivot). The suggested fix fails. |
| 8 | "rule + geometric IK: 1 correction" | **not shown, overstated.** The code as written needs about 15. |

## 1. Reproduction: holds

- Shared `heldF_cartoon_resp.npz` vs the investigator's `reFx_cartoon_resp.npz`: every array has max abs difference 0.0 (rot, dpos, and all 16 state baselines). The 4584 response records are identical. Hash unchanged in both.
- Frozen 5/22, v2 21/22 (only `head`): reproduced by my own engine.
- Qualifying list sizes (uncapped, `allq`): foot 109 entries / 13 distinct controls, toe 100 / 15, median 6 distinct, max 15. The "109" is (control, state) entries. Holds.
- Small inconsistency in RIG_REPORT: section 0 says "constant on 4 of the 9 rigs", section 4 says "no-op on 5 rigs". It is 5 (rigify, Mixamo, Jack, Jill, doll: every candidate is presented).

## 2. Truth audit: holds

Live, my own script (`code\live_cartoon.py`, `results\live_cartoon.json`): each control rotated 0.30 rad per open axis, in the default state and with the four `ikfk_switch` set to 0.
- Every truth control turns its joint 0.30 rad: 9 non-limb joints in the default state, the 12 limb FK controls only with the switch at 0 (0.00 in the default state).
- All 17 frozen misses are unshaped bones in hidden collections: 5 `MCH-*` helpers (hips, spine1, spine2, neck, head) and 12 `DEF-*` bones. They do turn the joint 1:1. They are not what an animator selects.
- Caveat on scoring: `spine3` on the cartoon (and MrBHead, doll) has no bone of its own and truth None, so it counts as right for every rule. The cartoon really has 21 scored joints.
- Bone counts differ a little from the investigator's (helper for hips moves 33 deform bones in my run, 29 in theirs; I count any matrix change above 1e-5). Not material.
- The shoulder L/R asymmetry is real (rotating `shoulder.L` moves 5 deform bones, `shoulder.R` 30, default state). Cause not checked by me either.

## 3. The "presented" rule

### 3.1 Recomputed: the numbers hold

| rule | sky | rigify | mixamo | cartoon | jack | jill | mrb | doll | rain | all 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| V0 frozen | 21 | 18 | 22 | 5 | 20 | 18 | 18 | 17 | 14 | 153 |
| V2 shape first | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 6 | 14 | 158 |
| **RC** cartoon rule (`present,` + frozen order) | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 17 | 14 | **169** |
| **RD** doll rule (`ik,carry,pivot,mixed,shape,dof,nmoved,...`) | 21 | 18 | 22 | 20 | 20 | 18 | 18 | 18 | 14 | **169** |
| present first, then RD order | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 18 | 14 | 170 |
| RDp: RD with `present` after `pivot` | 21 | 18 | 22 | 21 | 20 | 18 | 18 | 18 | 14 | 170 |
| RC with `mixed` before `pivot` | 21 | 18 | 22 | 22 | 20 | 18 | 18 | 17 | 14 | 170 |
| best single order found (in sample) | | | | | | | | | | 173 |

Source: `results\compare.txt`, `results\loo.txt`.

### 3.2 What "presented" really does

Over the candidates that appear in the scored joints' lists, "presented" is **identical to "has a custom shape" on 7 of 9 rigs** (`code\present_vs_shape.py`, `results\present_vs_shape.txt`, table below). It differs only on Mixamo (no shapes, all visible) and the doll (all bones visible). There it is the same for every candidate, so it switches the shape test off.

So RC is exactly: **v2 (shape first) on every rig, except on a rig where every bone is visible, where it falls back to the frozen order.** 169 = 158 − 6 + 17. The cartoon's gain (5 to 21) is the shape gain that v2 already had. Visibility never separates a control from a helper in this data. It only acts as a rig-level switch that fires on the doll.

| rig | scored candidates | presented | shaped | presented ≠ shaped |
|---|---|---|---|---|
| sky | 52 | 34 | 34 | 0 |
| rigify | 57 | 57 | 57 | 0 |
| mixamo | 22 | 22 | 0 | 22 (all visible, no shapes) |
| cartoon | 81 | 29 | 29 | 0 |
| jack / jill | 45 | 45 | 45 | 0 |
| mrb | 22 | 22 | 22 | 0 |
| doll | 36 | 36 | 17 | 19 (all visible) |
| rain | 115 | 64 | 64 | 0 |

### 3.3 Joint by joint, RC against RD

They differ on 3 joints out of 198:
- cartoon `spine2`: RC `ribs` (right), RD `MCH-ribs.flex` (hidden helper).
- cartoon `head`: both wrong. RC `torso`, RD `MCH-head.001`.
- doll `hips`: RC `waist` (wrong), RD `waist.001` (right).

Misses shared by both rules (26): torso or root winning spine joints on Jack (2), Jill (4), MrBHead (4), Rigify hips; doll foot and toe (4, truth disputed by the doll agent); Rain 8 (STR and Root bones); sky hips. These dominate the error and neither rule touches them.

### 3.4 Leave one rig out

Rule = order of 8 features (`present, ik, carry, pivot, dof, mixed, shape, nmoved`; tail fixed) × `pivot_good` in {0.005, 0.01, 0.02, 0.04}. Chosen on 8 rigs (best sum, all ties kept), scored on the 9th: min / mean / max over the tied rules. `code\loo.py`, `results\loo.txt`.

| held out | family C (present first) | family D (no present) | family CD (present anywhere) |
|---|---|---|---|
| sky | 21 / 21 / 21 | 21 / 21 / 21 | 21 / 21 / 21 |
| rigify | 18 / 18 / 18 | 18 / 18 / 18 | 18 / 18 / 18 |
| mixamo | 22 / 22 / 22 | 22 / 22 / 22 | 22 / 22 / 22 |
| cartoon | 20 / 20.7 / 22 | **13 / 14.9 / 20** | 13 / 16.5 / 22 |
| jack | 18 / 19.2 / 20 | 20 / 20 / 20 | 18 / 19.5 / 20 |
| jill | 17 / 18.4 / 20 | 18 / 18.9 / 20 | 17 / 18.4 / 20 |
| mrb | 18 / 18 / 18 | 18 / 18 / 18 | 18 / 18 / 18 |
| doll | **6 / 13.7 / 18** | **6 / 6 / 6** | 6 / 10.1 / 18 |
| rain | 10 / 11.8 / 14 | 12 / 13 / 14 | 10 / 12.0 / 14 |
| **sum held out** | 150 / **162.7** / 173 | 148 / **151.8** / 159 | 143 / **155.6** / 173 |
| in-sample best single rule | 173 | 171 | 173 |

Jack and Jill share one rig design. Leaving them out together: C 160.8, D 148.3, CD 153.3 (mean sums).

Choosing only among the named rules (`code\loo_named.py`, `results\loo_named.txt`):
- {RC, RD}: held-out sum 168. Without the cartoon, RD is chosen (cartoon 20). Without the doll, RC is chosen (doll 17).
- {V0, V2, RC, RD}: 157 to 168, mean 162.5. Without the doll, V2 and RC tie and V2 gives the doll 6.

What this says:
- Each rule is only learnable with its own rig in the data. Hold out the doll and the selection prefers shape early, and the doll falls to 6. Hold out the cartoon and family D falls to 13-15.
- The doll rule's family generalises worse than the cartoon rule's family (151.8 vs 162.7). But family C has "present first" fixed by construction, and that structure was itself chosen after seeing the cartoon. So 162.7 is still optimistic.
- **Honest expected score on an unseen rig: about 17 to 18 of 22** (LOO means 151.8 to 162.7 over 9 rigs = 16.9 to 18.1 per rig). The untuned frozen order gives 17.0. The real gain on a new rig is 0 to 1 joint on average, with a large spread: a rig of the cartoon or doll kind can lose 7 to 16 joints when the wrong family is picked.

Body control gate (the doll rule's 0.95): in sample 7/9 for gates 0.93-0.96 and 1.0. Leave one out: 5.67 of 9 on average, below the untuned 0.90 gate (6/9). The gate tuning does not survive held-out testing.

### 3.5 Robustness: visibility is session state saved in the file

The rule reads `Bone.hide` and `BoneCollection.is_visible`. Both are stored in the armature data and saved with the file. But the animator changes them all the time (show all layers, hide FK, rig UI buttons), and the file keeps whatever the last session left. So it is **session state that happens to be persisted**, not a property of the rig's design. The cartoon ships with DEF, MCH, ORG and the FK layers hidden; the same file saved by a user who pressed "show all" gives a different answer.

Simulated from the live collection membership (`code\scenarios.py`, `results\scenarios.txt`; the measurer reads exactly these two flags, so the simulation is faithful to it):

| scenario | RC sum (cartoon, doll) | RD sum (cartoon, doll) | RDp sum (cartoon, doll) |
|---|---|---|---|
| as shipped | 169 (21, 17) | 169 (20, 18) | 170 (21, 18) |
| all collections visible | **153 (5, 17)** | 169 (20, 18) | 169 (20, 18) |
| all visible and unhidden | **153 (5, 17)** | 169 | 169 |
| collections holding the truth controls hidden | **158 (21, 6)** | 169 | 165 (21, 13) |
| shapes on every bone (mechanism included) | 153 (5, 17) | 153 (5, 17) | 153 (5, 17) |
| no shapes at all | **133** (cartoon 9, Jack 8, Jill 6) | 153 (5, 17) | 153 (13, 17) |

- One "show all bone collections" click turns the cartoon from 21 to 5 under RC. Hiding the animator's layer turns the doll from 17 to 6.
- RD reads no visibility, so it is immune to these. Its floor is RD (169) under any visibility.
- Every rule that uses shapes (RC, RD, v2) falls to 5 on the cartoon when mechanism bones carry shapes. On the cartoon, measurement alone cannot separate `MCH-spine.flex` or `MCH-neck` from `spine` or `neck`: they turn the same bones by the same amount about the same point (live: 47/97 and 33/33 bones). Only rig data can.
- Side note: the measurer uses `is_visible`, not `is_visible_effectively`. No difference on these nine rigs (no nested collections, no solo; `results\probe_*.json`), but it would be wrong on a rig with nested or soloed collections.
- A "prefer the shallower bone" tie-break (no shapes, no visibility) is much worse (123 to 126; `results\shallow.txt`). It pulls in root and torso.

### 3.6 Which is the sounder basis

**RD (measurement first, shape as a tie-break) is the sounder basis.** It reads no session state, its order has a mechanical reason (exact pivot, all open axes), and its weakest point (shape) is shared by every rule that works on the cartoon. Put "presented" late, after `pivot` (RDp), and it adds the cartoon's `spine2` back without ever dropping below RD. RC's gain over v2 rests on one fact about one rig (every doll bone is visible) and is lost with one user click.

## 4. Keyed in an action: the facts hold, the signal fails

Live probe on all nine rigs (`code\probe_rig.py`, `results\probe_*.json`, `results\keyed.txt`):
- Cartoon: 4 actions (`Pose` is assigned to the rig, `Idle`, `Tail`, `Winkle`). Truth controls keyed: 9 of 21 (hips, spine, ribs, neck, head, both shoulders, both toes). No FK limb control is keyed. `hand_ik.*`, `foot_ik.*`, `foot_roll.*` and the poles are keyed. Holds.
- Sky: one action `Relax` keys all 22 truth controls and also every competitor (IK and FK sets, torso, master).
- Rain: 20 actions, all action-constraint face poses. They key 216 face mechanism bones and 0 truth controls.
- Rigify, Mixamo, Jack, Jill: no action. MrBHead and the doll only open as data blocks, so their actions were not loaded: **not checked**.

As a ranking signal:
- Keyed first: cartoon 21 → **10** (RC) and 20 → 10 (RD). It promotes `torso`, `ribs`, `shoulder.R` for the upper arm, forearm and thigh, and `foot_ik` for the shin. Sky and Rain: no change.
- Keyed as a late tie-break: 165 for all three positions tried (cartoon −4). Still harmful.
- It does tell something else: on the cartoon the limbs are animated in IK. Use it to choose how to report a limb (IK end and pole), not to pick the FK control.

Is FK the right target on a rig that ships in IK? For a joint table, FK is defensible: those are the only controls that rotate one joint. But for this file it is incomplete. The FK chain is dead until a switch is flipped, flipping one `ikfk_switch` moves the rest pose 0.16 to 0.40 m (the limb jumps from the animated IK pose to the FK rest), and the file's own animation uses `hand_ik` / `foot_ik`. For a full-body solver with pins, the IK end plus pole is the natural handle for hands and feet. The description must carry both, with the switch per limb. "21 of 22" overstates how ready the cartoon is.

Also new: the cartoon has the action `Pose` assigned. Every measurement and audit runs on that animated pose, not the rest pose. A solver that sets keyed channels (`hand_ik`, `hips`, ...) without keying them would lose the change on the next frame change. Not tested.

## 5. IK controls: the cause holds; a constraint-based chain works on both rigs

Reproduced (`code\ikchain.py`, `results\ikchain.txt`): shared chain cartoon 0 ends; geometric chain cartoon 14 ends (4 real + 10 hidden `MCH-foot*` bones) and 4 poles; Rain 2 → 50 ends and 18 → 43 poles. Other rigs unchanged.

Two alternatives tested:

| rig | IK-constraint targets only (ends / poles) | geometric, kept only if related to an IK constraint target (ends / poles) |
|---|---|---|
| cartoon | **4 / 4** right | 14 / 4 (the MCH foot bones are ancestors of the target) |
| rain | **4 / 4** right | 12 / 4 (all on the four limbs: target, its parents, foot roll) |
| rigify | 4 / 4, feet resolved to `foot_spin_ik` (a child of `foot_ik`) | 6 / 0 |
| jack, jill | 4 / 4, feet resolved to `foot_heel_ik` | 4 / 4 right |
| sky | 4 / 4, feet resolved to `IK_instep` | 8 / 4 (end plus its assistant) |
| mrb | 13 / 4: also finger IK (3-bone chains) and the tongue | 2 / 0 |
| doll | 10 / 2: switched-off and one-bone aim IKs included | 0 / 0 |
| mixamo | 0 / 0 | 0 / 0 |

- The IK constraint itself gives the chain (owner, chain count), the target and the pole. That is the generic definition the question asked for. It removes all of Rain's face false positives and finds the cartoon's eight.
- Its weak step is resolving an MCH target to the animator's control. "Nearest shaped ancestor" lands on a foot sub-control on four rigs. A measured confirmation (translate the candidate, the chain end follows 1:1 while the chain root stays) choosing among the target's ancestors would fix that. **Not implemented, not tested.**
- Non-limb IK (fingers, tongue) needs a filter by what the chain ends on (hand / foot joint). Not tested.

## 6. Switches: holds live

`results\live_cartoon.json`, `per_switch`. Flipping one property alone:
- `hand_ik.L.ikfk_switch` → `upper_arm.L`, `forearm.L`, `hand.L` become live. Same for R, and `foot_ik.L/R.ikfk_switch` → `thigh`, `shin`, `foot` of that side. Each FK control maps to exactly one switch.
- The other 10 properties alone make none of the 12 live.
- The measurer's state 1 flips all 14 at once (all 14 have `changes_influence`). Flipping `pivot_slide` alone moves deform bones 0.39 m at rest.

New: the rule's **output** never uses the per-switch states. For all 12 limb picks, and also for `hips` and `ribs`, the chosen state is 1 (all 14 flipped), even though each limb control also qualifies in its own single-switch state (6, 8, 13, 15) and hips and ribs qualify in the default state. Confirmed in the investigator's own output `t_R_cartoon.json`. A solver following the description would flip `pivot_slide`, `neck_follow`, `isolate` and the rest.

## 7. The head: a real limit of "pivot first", but fixable

Live at the measurer's 0.05 rad step (`results\live_cartoon.json`, `head`):
- `head`'s own head is 82.9 mm from `DEF-head`'s head (the control sits at the base of the neck). In the default state the neck turns half (`DEF-neck` 0.025 for 0.05), so the head appears to pivot 41.7 mm away. In state 1 it pivots 82.9 mm.
- `torso` rotates the head with pivots of 472 mm on X and Y. Only its vertical axis passes 16 mm from the head point: an accident of geometry. It qualifies on one of three axes (`mixed` = 1).

Fixes tested on all nine rigs (`code\headfix.py`, `results\headfix.txt`):

| fix | all 9 | effect |
|---|---|---|
| suggested: present, then "fewest bones among controls that carry the whole subtree" | 156 | head right; loses Rigify hands (tweak wins), cartoon `forearm.R`, doll shins, **Rain 14 → 5** |
| present, fewest bones moved outside the joint's subtree | 158 | head right; Rain 14 → 5 (flat and stretch trees) |
| **present, `mixed` before `pivot`** | **170** | head right, nothing lost |
| RDp with `mixed` before `pivot` | 169 | head goes to `MCH-head.001`, spine2 lost |

The principled fix is the doll agent's own signal: a control that passes on only some of its open axes passes by accident. Put that test before the pivot test. Caveat: chosen on the same nine rigs.

## 8. "Rule + geometric IK reporting: 1 correction": not shown

No solver was run. As the code stands, the description would need:
- 1 control fix: `head`;
- state fixes: 14 picks carry state 1 = all 14 switches. Either fix 4 switch settings by hand, or 14 state labels;
- 10 false IK ends (`MCH-foot*`) removed from the geometric IK list. The "presented filter on IK" is described, not implemented. The investigator's rule output `t_R_cartoon.json` has 0 IK ends.

That is about 15 corrections. It would be 1 only with two more steps that do not exist yet ("report the cheapest state in which the picked control qualifies" and "presented filter on IK ends"), plus the IK/FK switch classification, which lives in a side script (`switch_check.py`), not in the measurer. The investigator did mark the end-to-end test as not checked. The headline "1 correction" overstates it.

## What I did not check

- No solver, no end-to-end posing.
- No rig outside the nine. Jack and Jill count as one design.
- Linked or library-override rigs: whether collection visibility is overridable there.
- Actions in MrBHead and the doll (data-block load only).
- `rig_ui.py` behaviour (scripts disabled headless).
- Cause of the shoulder L/R asymmetry.
- The mirror claim (centre 0.25) and the channel map.
- Constraint-based IK with measured confirmation and a limb filter: proposed, not implemented.
- Large or combined poses (all tests use one axis at 0.05 or 0.30 rad).
