# Review of the Mixamo rig report (spike 7171)

Reviewer folder: `D:\bfa_spikes_work\7171-measure\per_rig\mixamo\review\`. Nothing was written outside it. Nothing was written on C:.
Build: `bfa_build_windows_Release_x64_vc17_Release`, always `-b --factory-startup --disable-autoexec`, one instance at a time, fresh `BLENDER_USER_RESOURCES` under `review\tmp\` (deleted after each run). `guess.py` was only read, not imported.

Measurer used for all my runs: a copy of `measure_frozen.py`, sha256 `5a8c264d...bf99` (same as `results\FREEZE.txt`). `score.py` and `label.py` copies differ from the shared ones only in the results path (checked with `diff`).

## Files

| file | what |
|---|---|
| `code\rv_run.py` | my runner: imports an FBX, applies perturbations, runs the frozen measurer, takes a wide before/after snapshot (all objects, selection, active object, mode, all actions with handles/extrapolation/modifiers, NLA strips, drivers, every pose channel incl. axis-angle and rotation mode, constraints (all RNA settings), custom props, data-block counts, evaluated matrices of every object and armature, evaluated mesh vertices; exact comparison, no rounding) |
| `code\rbf.sh` | headless launcher (own resources dir, logs to `logs\`) |
| `code\rv_score.py` | A, in-list, body, mirror v1, C per run |
| `code\margin.py` | which ranking key separates winner and runner-up, for every joint of 53 runs (the investigator's 24 result files plus my 29) |
| `code\body_order.py` | body control under non-uniform scale, with the response order changed |
| `code\rv_mirror_pairs.py` | every pair of v2 and rule M on the nine shared rigs, classified by name (names used only to check) |
| `code\rv_mirror_mixamo.py` | rule M pairs on the rotated Mixamo runs |
| `code\sel_probe.py`, `sel_probe2.py` | selection loss probe |
| `results\rv_*_mixamo.json` + `_resp.npz` | my 29 runs |
| `results\rv_scores_*.json`, `margins.json`, `body_order.json`, `mirror_pairs_check.json`, `mirror_ruleM_mixamo_runs.json` | derived results |
| `logs\` | stdout/stderr of every run |

## Verdicts

### Claim 1. Frozen measurer reproduces: A 22, B 18, body right, mirror 8/8, C 22 — **holds**
- My own run `rv_base`: the whole `analysis` block is identical (`==`) to `results\devF_mixamo.json`, and `hash_before` is identical.
- Scored with the shared `guess_mixamo.json`: A 22, in-list 22, B 18, guess-only 18, body `Hips`, mirror v1 8/8, C 22.

### Claim 2. The 4 B losses are a name clash in `guess.py` — **holds**
- Read `guess.py` lines 32-52 and 104-106. `LeftUpLeg` -> tokens `up leg` -> "thigh" (line 43). `LeftLeg` -> `leg` -> "thigh" by the catch-all (line 45). `_pick` takes the fewest tokens, so `LeftLeg` wins. No shin is left.
- My scoring shows the same 4 misses: thigh = `LeftLeg`, shin = None, both sides. The measurer is not involved.

### Claim 3. 23 runs all A 22, rig and animation exactly unchanged — **partly wrong**
What holds:
- A strict 22 in all 23 of the investigator's runs (re-read from their JSONs).
- Animated vs clip-removed runs: same best control for every bone, same liveness, same mirror pairs (archer, run, rumba; also xbot_base vs xbot_pose).
- My 28 extra probes keep A 22 for: non-uniform object scale (3:1 on each axis, and 1.3:1), Euler XYZ / ZXY / axis-angle / mixed rotation modes, random poses with 60 to 170 degree rotations on every bone, a crouch pose, pose-bone scale on Hips, Spine and LeftArm, Limit Rotation on the knees, a driver on Spine2, a child Empty on the hand, a second armature with Copy Rotation from the first, an action with keys on only some channels, the action moved into an NLA strip, unkeyed pose edits on an animated rig, and a combination (non-uniform scale + rotz 30 + mixed modes + random pose + child + second armature).
- Unkeyed pose edits on an animated rig survive the measurement (`rv_arch_unkeyed`, `_partial_unk`, `_nla_unk`: all three edited bones unchanged after).
- Evaluated matrices of every object and armature, and evaluated mesh vertices, are bit-identical before and after in all 29 runs.

What is wrong:
- **"Exactly unchanged" is false.** The measurer deselects the character meshes. Every run with a selected bound mesh: `selected_objects` differs after. Cause isolated in `sel_probe.py`: setting `hide_viewport` on and off (the mesh hiding in `collect`) drops the object selection. The active object is kept. Both the measurer's hash and the investigator's snapshot are blind to selection, so all their "equal" rows hid this. Small, but it is a visible change in the user's scene.
- **"Body control right" under non-uniform scale is luck.** With object scale 3:1 (`rv_nu_x`, `rv_nu_up`, `rv_nu_z`) no control passes the rigid translation test: `frac_union` is 0.0 for every control. `Hips` comes first only because it is the first pose bone. Moving the Hips responses to the end of the list (same data) makes `Spine` the body control (`body_order.py`, `results\body_order.json`). The test divides by the mean scale and allows 20 %; a 1.3:1 scale still passes. The investigator did not test non-uniform scale (listed as not checked).
- **"The margin is a single bone in 6 joints" is wrong.** `margin.py` recomputes the ranking key. In the investigator's runs no joint is decided by "bones moved". The 5 joints they name (spine2, head, farm, hand, shin) are decided by the number of qualifying channels: own bone 3, the parent 1 (only its twist about the shared bone line passes). The other 16 are decided by the 1 % pivot gate (own bone 0 mm). Over 53 runs: pivot gate 652, channels 445, no runner-up 65, bones moved 3, carries-children 1. The margin is wider than stated, not thinner.
- A one-bone margin does appear when a knee has a Limit Rotation constraint (`rv_limitknee`: shin decided 3 vs 4 bones moved). Still right.
- **A constraint breaks A.** A Copy Rotation on Spine1 from Spine (mix Add, local; a common spine-follow setup) gives A 21: for joint spine1 the measurer picks `Hips` (pivot 102 mm) over `Spine`. Spine now turns its children at 2x, so it fails "carries children" (the 2nd ranking key). The animator still uses Spine. `rv_copyrot`.
- An IK constraint on the forearm (target an Empty) gives A 21 (farm_L -> `LeftArm`). That is a changed rig, so I do not count it against the claim, but the measurer returns a wrong control instead of "IK-driven".
- **Y-up is not "invariance".** With the rig lying y-up, "height" is the world z extent: 0.173 instead of 1.737. Every gate (pivot 1 % and 8 %, location step, mirror tolerance) is 10 times too small. A stays 22 only because the own bone has 0 mm pivot. Qualifying lists shrink (Head 6 -> 2, 12 joints have no runner-up at all).
- Run count: the table has 22 distinct variants plus `repro2`, so "23 robustness runs" counts the reproduction.

Not checked by anyone: the interactive UI (undo stack, file dirty flag, edit/pose mode), shear, bone selection in this build's API, a linked rig.

### Claim 4. Mirror fails under rotation; rule M fixes it with no loss on nine rigs — **mirror failure holds; "no loss" is wrong**
- The failure under rotation holds: `_mirror` uses the plane x = const in world space.
- The 8 truth pairs are not lost on any rig (reproduced). But rule M adds false pairs:
  - **Rain: +99 pairs.** 71 are right by name. **20 are certainly false**: 18 pairs of two midline controls (`FK-Neck` / `HNG-Neck`, `DEF-Head` / `HNG-Head`, `FK-Chest` / `FK-Chest_Child`, `DEF-Spine1` / `STR-Spine1`, `BB-Chin.M` / `P-BB-Chin.M` ...) and 2 midline-with-side pairs. 8 more join unrelated face bones (`DEF-Cheek_1_1.L` / `DEF-NoseRing_4.R`). Cause: the new "nearest head" central test lets a midline control pass when a second control sits almost on the same head.
  - The other 8 rigs: 23 pairs added, all right by name.
- **On a rotated Mixamo rig rule M gives wrong finger pairs.** `xbot_pose_s1_rotz200`: 20 pairs, 9 wrong (`LeftHandMiddle3` / `RightHandIndex3`, `LeftHandRing3` / `RightHandMiddle3` ...). My `rv_combo` (rotz 30): 6 of 20 wrong. The estimated plane is off by 0.6 to 0.8 degrees (the mean of a 0.04 direction bin, never refined), which shifts the mirror by about one finger spacing. The 8 limb truth pairs still score 8/8, which is why the investigator saw "0 -> 8". `rotz37` (no extra scale) is all right (error 0.12 degrees).
- Files: `results\mirror_pairs_check.json`, `results\mirror_ruleM_mixamo_runs.json`, `logs\mirror_pairs_check.txt`.

### Claim 5. Rule L: Mixamo 18 -> 22, doll 8 -> 12, no loss — **numbers hold; generic only in form**
- Reproduced exactly: sum B 137 -> 145, changes only on Mixamo and the doll.
- It fires on two naming schemes (`UpLeg`/`Leg`, `lap`/`leg`), but both are the same `guess.py` bug: the catch-all `"leg" -> thigh` (line 45). Rule L is a tree-based repair of that one guesser failure. Fixing line 45 (treat a bare "leg" as ambiguous) would be the direct fix.
- It fired on 2 rigs, both already seen. 0 firing cases on unseen rigs, so "generic" is not shown.
- Unchecked risks: a two-segment leg (thigh directly parent of foot) would be "repaired" wrongly; the midline test uses world x, so it is not rotation-safe.

### Claim 6. C is "sound in structure but fragile (tip bones, z-up, T pose)" — **mostly holds; "T pose" is not shown**
- Tip bones: confirmed. Archer 15/22: head = `LeftEye`, legs shifted by one because `Toe_End` is tracked.
- z-up and orientation: confirmed by the investigator's rotz and y-up rows.
- "T pose": `label.py` reads rest heads and tails only, so the current pose does not matter. My random-pose and crouch runs give C 22. What it needs is a rest pose with the arms out. An A-pose rest was never tested. The investigator's "rotz200 with a pose: 6/22" is caused by the rotation, not the pose.
- New: C also depends on proportions. Object scale 1:3:1 (taller) gives C 8/22 (`rv_nu_up`): the 2 % midline band grows with height and swallows the legs.

### Claim 7. "The solver would work from this with 0 hand corrections" — **not shown (inferred)**
- No solver was run. The report itself says "whether the solver result is better with this description was not tested". The "0 corrections" is A 22 restated.
- On Mixamo the answer "control = the joint's own bone" is the identity. A solver gets 22/22 from that without any measurement. So Mixamo cannot show that measuring helps the solver.
- Hinge axes and joint limits, which a solver needs, were not measured.

## New findings (not in the investigator's report)
1. The measurer deselects the bound meshes (hide/unhide). Neither proof sees it.
2. Body control detection fails silently under non-uniform object scale (beyond about 20 %). The reported "right" is the first pose bone.
3. One Copy Rotation constraint (spine follow) is enough to flip a joint to the wrong control.
4. "Height" is the world z extent. With a y-up rig all gates are 10x too small.
5. Rule M adds about 20 certain false pairs on Rain and wrong finger pairs on rotated rigs.
6. The decisive ranking keys on Mixamo are the pivot gate and the channel count, not "fewest bones moved".

## What I did not check
- The interactive UI: undo stack, file dirty flag, measuring in edit or pose mode, viewport hide state of collections.
- Shear (parent with non-uniform scale and rotation in one object chain), negative scale (mirrored object).
- Rule M on a rig that is both rotated and asymmetric.
- Rule L on any new rig.
- The other Mixamo characters beyond Archer for my probes (I used xbot and Archer only).
- I ran each probe once (the evaluation is deterministic per the first report).
