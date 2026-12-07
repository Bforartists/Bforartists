# Review of rig `cat` (frozen puppet skeleton method)

Reviewer reran everything under `per_rig\cat\review\`. The tester's files were not changed. The rig was never saved.
Scripts: `review\scripts\` (inspect_rig.py, state_wrap.py, run_all.ps1, compare_runs.py, margins.py, make_variants.py, axes.py). Logs: `review\logs\`.

## Short verdict
The numbers are real and reproduce exactly. But this rig is the trivial case for the method. All 21 bones deform, every bone has its own
weights, there are no constraints or drivers, and the bones form a plain FK tree. Any method that copies the rig's parent tree and drops
unweighted bones gets the same score. The derived tree is the rig's parent tree, joint for joint. The perfect check (0.0 %) is
tautological for a skeleton with one bone per joint on an FK rig. The tester did not say this. The result tells us almost nothing about the hard
case: control rigs. It does show three general weaknesses the tester missed or understated (see check 7).

## 1. Reproduction: holds
- Frozen script hashes match FREEZE.txt. derive, check and score were run twice (run1, run2), plus a `--debug` run, and derive and check were also run inside a
  state wrapper. All `skeleton.json`, `stats.json`, `check.json`, `score.json` are identical to the tester's, timing fields aside (compare_runs.py).
- Score: 19 truth, 21 derived, 19 matched, 0 missing, 2 extra (`GLTF_created_0_rootJoint`, `Mouth_0`), 0 wrong parent, bones 19/20 = 95.0 %,
  recall 100 %, precision 90.5 %. Same as reported.
- Deterministic: yes. Starting derive from a non-rest user pose (some bones in Euler XZY mode) gives the same structure and the same pivots (0.0 difference);
  only stretch_ratio noise at 1e-7 changes.
- Cost (rough, machine loaded): derive 246 evaluations, 0.43 s in script, 1.0 to 1.2 s wall. check 52 evaluations, 0.1 s, 0.8 s wall.

## 2. Truth table: holds (plausibly blind, fair, reviewer agrees)
- sha256 `616deeb9...a1bb1973` matches. Folders and inspect.py are from 15:10:23, truth.json from 15:10:36, the first derive output from 15:10:41.
  The weights quoted in the truth note (Mouth 196 / 241 verts, shoulders 30 to 33) match my own dump, so the inspection really ran before the truth was written.
- Blindness has little value here: the truth is the rig's parent tree minus the unweighted root, and so is the derived result.
- Fairness: I agree with every call. The jaw riding on the head follows the dev precedent (bird: `DEF-Beak_Lower` in the head joint).
  The zero-weight import root at the origin is not an articulation. Shoulders (1.3 to 1.4 % of the surface, own pivot) are fair joints. No reviewer truth was written, because I
  have no disagreement. The score under my truth is the same.
- Bias: neutral to slightly against the method (the jaw counts as extra). With a jaw joint accepted: 20 matched, 1 extra, bones 20/20.
- Limit of any truth on this rig: each hind leg has only 3 bones (hip, one mid joint, paw), and the front legs have shoulder, leg and paw. The puppet skeleton cannot
  have more joints than the rig, so a real cat's knee and hock cannot both appear.

## 3. Explanations of the misses
- Root extra: **verified, explanation slightly imprecise.** The zero-weight rule skips root bodies entirely (`derive.py` line 733: `if pi < 0: continue`),
  and the root is the body with the largest subtree mass. So an unweighted parentless bone above the whole body always survives as joint 0.
  The debug cluster table shows cluster 0 with mass 0.0 and no parent. This is general: it applies to every glTF or FBX import with an unweighted root.
- Mouth extra: **verified, one number wrong.** The jaw is posed on its own. Rigid test against the head: 6.7 % of height and 34.7 degrees (limits 0.2 % and 1.5 degrees).
  Pivot residual in the head: 0.0000 %. The helper rule uses the area share, which is 1.46 % (limit 0.6 %), not the 9.3 % vertex share the tester quoted. The conclusion holds either way.
- "No guesses needed: the tree is the bone tree": true, and that is the main finding the report should have led with.

## 4. Usability and correction count: partly
- Structure: a solver posing this tree gives a sensible cat pose. All legs, the tail, the head and the spine are separate, with correct parents. I agree with 2 corrections to reach the truth
  (drop or re-root the origin root, merge the jaw), or 1 if a jaw is wanted. The origin root is mostly harmless. It sits on the ground under the belly
  and acts as a world root. Its rotation duplicates the pelvis rotation, so a solver has a redundant degree of freedom there.
- Missed: **joint orientations are unusable.** Rest orientation is taken from the main bone. In this glTF import, every bone axis is exactly 90 degrees off its
  segment (pivot to child pivot) for all 15 joints with children (axes.py). The hind-leg bones of the left and right sides point in opposite directions (180 degrees after mirroring).
  The tester's "left and right are the same" holds only for pivots (mirror error 0.4 to 0.5 % of height) and for lengths. A solver that uses joint axes for twist, limits or
  hinge planes would get every axis wrong. This is one systematic fix (derive the frame from pivot to child), not a hand correction.
- `kind` labels are wrong, as the tester said (front legs and neck "digit", Back_9 "end", tail "limb"). They were not scored.
- What a user would notice first: with a position-only solver, nothing serious, maybe a joint on the floor. With a solver that uses joint frames, wrong rotation axes on every limb.

## 5. Check numbers: partly (true, but they carry no information)
- Poses: ±0.1 / 0.2 / 0.35 rad per axis on 40 % of the bones. Every joint rotated against its parent in 6 to 19 of the 24 poses, by up to 14 to 32 degrees (margins.py, from a pose dump).
  So every joint was really exercised. The amplitudes are realistic for a cat. Jaw yaw and roll and paw roll are not anatomical, but they do no harm here.
- There is no stretch, no bendy bone (all bbone segments 1, stretch about 1e-7) and no constraint, so "the rig stretches here" never applies. An error could only come from the tree.
- With one bone per joint on an FK tree, the fit is exact by construction. The 0.0 % proves only that the derived tree equals the bone tree. The 0.02 degree rotation error
  is the arccos noise floor, not a real error.
- Does the check have power on this rig? Yes. Frozen check.py on edited skeletons (variants\, probes only):

| skeleton fed to check.py | max joint err % h | joints >1 % | poses any joint >3 % | worst vertex % h | median joint err |
|---|---|---|---|---|---|
| derived (as is) | 0.00004 | 0 | 0 | 0.0001 | 0.0 |
| tester's truth (jaw merged into head, no origin root) | 1.75 | 1 | 0 | 2.12 | 0.0 |
| tail chain parented to Back_9 (wrong parent) | 11.85 | 3 | 6 | 13.70 | 0.0 |
| left thigh parented to Back_9 | 9.64 | 3 | 4 | 11.89 | 0.0 |
| left front paw parented to shoulder | 7.68 | 1 | 4 | 9.13 | 0.0 |

  A single wrong parent shows up clearly in the max and count figures. The median figures stay 0.0 even with a wrong parent, so medians alone must not be read as "tree correct".
  Merging the jaw costs about 2 % of height at the muzzle in strong poses.

## 6. Does derive leave the rig as it was: partly (pose yes, selection no)
- Pose (all channels, rotation modes), constraints, drivers, custom properties, bone hide and select, active bone, collections, visibility, frame, mode, modifiers and the deformed
  vertices are all unchanged (max difference 0.0). This holds from the loaded state and from a non-rest user pose.
- **Not restored: object selection.** derive and check both hide every other object (`hide_viewport`) and unhide it afterwards. Blender deselects hidden objects, so
  `Object_7`, `Object_8`, `Object_9` and `studio_feline.smd_20` go from selected to unselected (state_wrap.py, wrap\state_*.json). The script's "restore error 0.0" compares pose matrices only,
  so it cannot see this. This is general, not cat-specific.

## 7. What the tester missed
1. That this is the trivial case: derived tree = rig parent tree (margins.py: identical, 21/21). The closest pair to merging is at 5.6 % of height and 33 degrees,
   28 times the 0.2 % rigid limit. The next-best wrong pivot is at 3.1 % of height or more, 4 times the loose limit. Nothing was ever near a threshold. The smallest bodies, the paws, have 0.88 % area,
   1.5 times the helper limit. They are not contained in the parent span, so the helper rule could not fire anyway.
2. That the check is exact by construction here, and that its medians hide wrong parents (table above).
3. Joint orientations are 90 degrees off on every joint, and the hind legs flip between left and right (check 4).
4. Selection is lost after derive and check (check 6).
5. The root survives because roots are exempt from the zero-weight rule, not only because the body hangs below it (check 3).
The report states only what was run, and presents no variant as a result. Its claims on constraints, drivers, stretch, bbones, height and tolerance hold.

## 8. What this rig teaches
A clean, deform-only FK rig is where motion evidence adds nothing. Posing each bone independently can only recover the parent tree that was put in, with huge margins.
So a perfect score here is a floor test, not evidence that the method works. It does confirm that the twist, helper, lone-tip and fan rules do not misfire on small real parts
(paws at 0.9 % of the surface), and that tolerances scaled by the body length (0.705, not the 0.393 height) do no harm on a long animal. The rig exposes three general issues
that the hand-built dev rigs could not show:
(a) imported rigs carry an unweighted root, and the method always keeps it as joint 0;
(b) imported rigs have arbitrary bone axes (here 90 degrees off every segment, with the left and right hind legs flipped), and the method copies its joint frames from those axes. The probe points and the twist axis come from the same bones, so the twist rule
would judge "twist" about a wrong axis if a rig ever posed such bones with single-axis rotations;
(c) the `kind` guess fails on a quadruped without a spine twin.
Real evidence for the method must come from rigs with controls, constraints and stretch.

## Safe to rely on
- Score 19/21/19/0/2/0, bones 95 %, reproduced and deterministic. The truth is fair and plausibly blind.
- Pivots, parents and bone assignment are all correct for this rig. Left and right pivots mirror within 0.5 % of height.
- Pose restore is exact (0.0), from rest and from a user pose. No data-blocks are added, and visibility is restored.
- The check is able to detect a wrong parent on this rig (7.7 to 11.8 % max error).

## Do not rely on
- This rig as evidence that the method derives skeletons from control rigs. It is equal to copying the parent tree.
- check.py's 0.0 % as validation. It is exact by construction for a one-bone-per-joint FK tree. Medians stay 0 even with a wrong parent.
- Joint rest orientations (`rest_quat_wxyz`). They are 90 degrees off the segment on every joint, and the hind legs are flipped between left and right.
- `kind` labels.
- "Rig left exactly as it was". Object selection is cleared by derive and check.
