# Mixamo rig report (spike 7171, per-rig investigator)

Work folder: `D:\bfa_spikes_work\7171-measure\per_rig\mixamo\`. Nothing was written on C:, nothing in `D:\LIBRARY`, nothing in the shared `code\`, `results\`, `scripts\` of the first agent. Build: `bfa_build_windows_Release_x64_vc17_Release`, always `-b --factory-startup`, one instance at a time, fresh `BLENDER_USER_RESOURCES` per run under `tmp\`.
Everything marked "not checked" was not run.

Files I made: `code\run_m.py` (runner), `code\score_gen.py` (scoring for any Mixamo character), `code\make_table.py`, `code\mirror_gen.py` + `mirror_exp.py` + `mirror_exp2.py` (mirror rule), `code\guess_fix.py` (leg-role rule), `code\neg_control.py`, `code\probe.py`, `code\run_all.sh`, `run_all2.sh`. Copies of the first agent's `measure_frozen.py` (sha256 `5a8c264d...bf99`, same as `results\FREEZE.txt`) and `measure_v2.py` (sha256 `3a1e4f65...3c00`) are in `code\`. Raw results: `results\*_mixamo.json`, `*_resp.npz`, `score_*_mixamo.json`, `ROBUSTNESS_TABLE.md`, `mirror_variants_*.json`.

## 1. Reproduction

Rerun of the frozen measurer on `xbot.fbx` (`wm.fbx_import`, extras = the 22 truth bones, same as `tmp\extra_mixamo.json`): `results\repro_xbot_mixamo.json`, scored by `code\score.py` (copy).

| number | first report | mine |
|---|---|---|
| A strict | 22/22 | 22/22 |
| A truth control in qualifying list | 22/22 | 22/22 |
| B (guess.py bones) | 18/22 | 18/22 |
| guess.py alone | 18/22 | 18/22 |
| body control | `mixamorig:Hips`, right | same, right |
| mirror pairs (v1, truth pairs found) | 8 of 8 | 8 of 8 |
| C (name-free labelling) | 22/22 | 22/22 |
| evaluations, seconds | 496, 0.2 s | 496, 0.15 s |
| hash before = after | true | true |

The whole `analysis` block (fk, body_ranking, ik_candidates, locks, liveness, mirror) is identical to `D:\bfa_spikes_work\7171-measure\results\devF_mixamo.json` (checked with `==` in python). The hash_before is identical too. No difference found.

Note: `xbot.fbx` already imports with object scale 0.01 and rotation 90 degrees about X (`INFO` line in `logs\repro_xbot.out.txt`). So "armature scaled 0.01 and rotated" is the baseline of this rig, not a new test. I tested other values below.

## 2. Audit of the truth and of the 4 B losses

**Truth.** `skel_mixamo_after.json`: the FK control of each joint is the joint's own bone. On a plain skeleton with no helper bones there is no other possible animator control, so this truth is not a choice. Body control = `Hips` (translation of `Hips` moves 100 % of the tracked bones rigidly; the next control, `Spine`, 83 %; `results\repro_xbot_mixamo.json`, `body_ranking`).

**The 4 B losses** are `thigh_L`, `shin_L`, `thigh_R`, `shin_R` (`results\score_repro_xbot_mixamo.json`). Cause, read in `C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2\guess.py` (read only) and checked by running its tokeniser:
- `mixamorig:LeftUpLeg` splits into tokens `up leg`. `mixamorig:LeftLeg` splits into `leg`.
- `role_of` gives both the role "thigh" (`"up" and "leg"` rule, and the catch-all `"leg" -> thigh`).
- `_pick` takes the bone with the fewest extra tokens. `LeftLeg` (1 extra) beats `LeftUpLeg` (2 extra). So thigh = `LeftLeg` (really the shin), and no bone is left for shin. Result: thigh wrong, shin = None, on both sides. foot, toe, clavicle, arm, spine all right.
- It is a name-convention clash: in Mixamo "Leg" means the lower leg. The measurer is not involved. B is 18 only because of this.

**Sample of hits** (A strict, all 22 are hits). Why the measurer picks the right bone, from the `qualifying` lists (`results\repro_xbot_mixamo.json`):
- Controls that pass the 1:1-about-own-head test include the true bone plus its ancestors when a twist about the shared bone line passes within the pivot gate. Example: `Head` qualifies 6 controls (`Head`, `Spine2`, `Neck`, `Spine1`, `Spine`, `Hips`).
- The own bone wins by the ranking keys: pivot at most 1 % of height (own bone 0 mm), then fewest bones moved. Deciding key per joint: `spine2` 42 vs 52 moved, `head` 1 vs 41, `farm_L` 17 vs 18, `hand_L` 16 vs 17, `shin_L` 3 vs 4; the others by the pivot gate (ancestor pivot 25 to 113 mm).
- That is a sound reason, not luck, for a plain skeleton: a bone's own control moves one bone fewer than its parent's. The margin is exactly one bone in 6 cases. It would tie if a parent bone were not a tracked deform bone (not tested here, not the case in Mixamo).
- The qualifying lists of ancestors change with pose (order and membership of `Hips`, `Spine`; compare `xbot_base` and `xbot_pose`). The best control never changed in any run.

**C (name-free labelling) on xbot: 22/22. Sound or luck?** Partly structural, partly luck.
- Sound: feet = lowest tails, hands = outermost tails, the finger fan is cut at the bone with 3 or more deform children, the leg path then has exactly 4 bones and the arm path 4. No merging needed.
- Luck / fragile: it needs (a) no tip bones tracked, (b) z up and +x = left, (c) a T pose. On xbot the tip bones (`HeadTop_End`, `Toe_End`, eyes) have no weights, so they are not tracked. In files where they are tracked, C falls (table below): `Archer` and `Rumba Dancing` 15/22 (leg path gets 5 bones, head = an eye or the tip). Rotated about z by 37 degrees: 12/22. Y-up: 9/22. Rotated 200 degrees with a pose: 6/22 (left and right swapped).
- The Blender FBX importer gives every end bone the length of its parent (`Head`, `HeadTop_End`, `LeftEye`, `LeftFoot` all 0.138 m in `archer_f1`), so length cannot separate tip bones. I found no rule for this. Not solved.

## 3. Robustness (frozen measurer, all rows `results\<tag>_mixamo.json`, table in `results\ROBUSTNESS_TABLE.md`)

All characters use the same measurer, no change. Truth for other characters = same bone names after removing the prefix (`mixamorig:`, `mixamorig1:` or none). "Snapshot" = my own independent proof in `run_m.py` (action keys with handles, every pose channel, evaluated bone matrices, frame, object matrix), before vs after. "Hash" = the measurer's own hash. B only where `--guess` was run.

| run | what | A | in list | B | body | mirror v1 | C | hash | snapshot |
|---|---|---|---|---|---|---|---|---|---|
| xbot_base | xbot, as imported (scale 0.01, rot 90 X, no clip) | 22 | 22 | 18 | ok | 8 | 22 | equal | equal |
| xbot_scale1 | object scale 1 | 22 | 22 | - | ok | 8 | 22 | equal | equal |
| xbot_scale100 | object scale 100 | 22 | 22 | - | ok | 8 | 22 | equal | equal |
| xbot_fbx001 | import global_scale 0.01 (object scale 0.0001) | 22 | 22 | - | ok | 8 | 22 | equal | equal |
| xbot_fbx100 | import global_scale 100 (object scale 1) | 22 | 22 | - | ok | not run | 22 | equal | equal |
| xbot_s001_rotz37 | scale 0.01, extra rotation 37 degrees about z | 22 | 22 | - | ok | **0** | 12 | equal | equal |
| xbot_pose_s1_rotz200 | random pose + scale 0.5 + rotz 200 | 22 | 22 | - | ok | **0** | 6 | equal | equal |
| xbot_yup | object rotation 0 (character y-up) | 22 | 22 | - | ok | 8 | 9 | equal | equal |
| xbot_pose | non-rest pose (random 10 to 35 degree rotation on every bone) | 22 | 22 | - | ok | not run | 22 | equal | equal |
| archer_f1 / f40 / noanim | Erika Archer, clip 1-71, frame 1, frame 40, clip removed | 22 | 22 | 18 | ok | 8 | 15 | equal | equal |
| ch29bd_f1 / f30 | CH29 Breakdance (no mesh, 65 bones), clip 1-64 | 22 | 22 | 18 | ok | **7** | 21 | equal | equal |
| ch29_f1 | Ch29_nonPBR (69 MB, 18705 verts), 2-frame clip | 22 | 22 | 18 | ok | 8 | 21 | equal | equal |
| run_f1 / f35 / noanim | F_Running To Turn, clip 1-69, frames 1, 35, clip removed | 22 | 22 | 18 | ok | 8 | 22 | equal | equal |
| lola_f1 | Lola B Styperek, 2-frame clip | 22 | 22 | 18 | ok | 8 | 22 | equal | equal |
| rumba_f1 / f30 / noanim | Rumba Dancing (no mesh, 67 bones) | 22 | 22 | 18 | ok | 8 | 15 | equal | equal |

Cost: 0.1 to 0.3 s, 310 to 496 evaluations per run (fewer on files where the importer marks 15 to 46 bones as connected: their location channels are not nudged).

Findings:
- **Measuring is invariant** to object scale (0.0001 to 100), import scale, pose, frame, object rotation and clip. A strict 22, body = `Hips` in all 23 runs.
- **Animation:** with a clip assigned the measurer still works and leaves the clip exactly unchanged. A depsgraph update after a pose-channel write does not re-evaluate the animation, so the nudge survives (`code\neg_control.py`, `logs\neg_control.out.txt`: nudged quaternion kept in both the original and the evaluated pose). Animated and clip-removed runs give the same best control for every bone, the same liveness map and the same mirror pairs. Only the order of ancestors inside the qualifying lists differs. Negative control: the snapshot changes for a 1e-6 change on a keyframe, on a pose channel and on the frame, and is equal again after each restore.
- **Not checked:** playing the clip while measuring, the interactive UI (undo stack, selection), non-uniform object scale, shear, measuring with a time change between nudge and read.
- **Miss 1, mirror under an object rotation:** v1 and v2 find 0 of 8 pairs when the armature object is rotated about z (rows rotz37, rotz200). The cause is in `_mirror`: it mirrors across the plane `x = const` in world space.
- **Miss 2, mirror on `CH29 Breakdance`: 7 of 8.** `LeftShoulder`/`RightShoulder` heads are 3.59 cm off the midline, and the "central control" test skips controls closer than `0.02 * height` = 3.66 cm to the plane. So the pair is dropped. (On xbot the shoulder heads are farther out, so it passed.)
- **Miss 3, C**: see section 2. It depends on orientation, a T pose and untracked tip bones.
- B stays 18 on every character (same name clash).

## 4. Separating signal and rules (no rig or bone names), tested offline

### Rule M (mirror), two parts
1. Central test: a control is on the symmetry plane when its own head is the nearest control head to its mirrored point (instead of "closer than 2 % of height to the plane").
2. Plane: estimate the plane from the data instead of "world x". Vote on the direction of the difference vectors of all pairs of deform heads (every left/right pair gives the same direction), take the 6 strongest direction bins, score each by how many heads find a mirror partner within 2 % of height, and keep world x unless a candidate gains more than 5 %.

Code: `code\mirror_gen.py`. Same pairing logic as `measure_v2._mirror` (states 0 and 1, same response sets, Jaccard at least 0.8, nearest mirrored head); the channel map is left out (the first report found it wrong). Tested by replacing `_mirror` in a copy of `measure_v2` and re-running `analyse` on the saved collections (`code\mirror_exp.py`, `results\mirror_variants_9rigs.json`). Number = truth mirror pairs found, of 8:

| variant | sky | rigify | mixamo | cartoon | jack | jill | mrb | doll | rain | sum |
|---|---|---|---|---|---|---|---|---|---|---|
| v2 as is (reproduces the first report's v2 numbers) | 2 | 6 | 8 | 7 | 7 | 7 | 6 | 8 | 5 | 56 |
| central = nearest only | 2 | 7 | 8 | 8 | 8 | 8 | 7 | 8 | 6 | 62 |
| plane estimated only | 2 | 6 | 8 | 7 | 7 | 7 | 6 | 8 | 5 | 56 |
| both | 2 | 7 | 8 | 8 | 8 | 8 | 7 | 8 | 6 | **62** |
| v1 as is, for reference | 0 | 0 | 8 | 1 | 1 | 1 | 5 | 7 | 0 | 23 |

No rig loses a pair. Gain +6 in total (rigify, cartoon, jack, jill, mrb, rain +1 each). The estimated plane is not chosen on any of the 9 unrotated rigs (it stays world x), so it changes nothing there.
On my Mixamo runs (`code\mirror_exp2.py`, `results\mirror_variants_mixamo_runs.json`): rotz37 0 -> 8, rotz200 0 -> 8 (estimated plane chosen), `CH29 Breakdance` 7 -> 8, all other 8 stay 8.
Weak spots of Rule M: pair count rises (rain 259 -> 358, cartoon 105 -> 112); I did not check that the extra pairs are right, only that the truth pairs are found. Rule M is not checked on a rig that is both rotated and not mirror-symmetric. The rule was found on Mixamo, so only the 8 other rigs are "held out" for it. It only fixes the mirror table, not the choice of control.

### Rule L (leg roles of the name guesser), geometry and tree only
If the guess has a thigh and a foot on one side but no shin, and the guessed thigh bone is the parent of the foot bone, then shin := that bone and thigh := its parent, provided the parent is not on the body midline. Code: `code\guess_fix.py`, uses `results\guess_*.json` and the shared result JSONs (read only). B strict before -> after:

sky 21 -> 21, rigify 18 -> 18, **mixamo 18 -> 22**, cartoon 4 -> 4, jack 20 -> 20, jill 18 -> 18, mrb 16 -> 16, **doll 8 -> 12**, rain 14 -> 14. Sum 137 -> 145, no loss. The doll gain is a side effect I did not look at before running; it changes the same kind of joint (the guessed "thigh" was the lower leg). Note: guess-only G is not changed by this test (it keeps `guess.py`'s own controls). The new bone must be among the tracked bones for B to count; in the doll and Mixamo it was.

### Not solved
- Choosing among several passing controls: Mixamo has no such case (A strict 22 everywhere), so I have no signal to offer for the ranking problem. My finding is only that on a plain skeleton "fewest bones moved" is a sound separator because the own bone moves one bone fewer than its parent.
- C with tip bones and orientation: no rule found (tip bones cannot be told apart by length in FBX imports).

## 5. Would the solver work from this?

For this rig, yes for FK, with these conditions:
- Measuring alone (bones given): 22 of 22 joints have the right FK control, body control right, no switches, no IK controls (the measurer reports 0 IK candidates and 0 switches on every Mixamo run, correct: there are none). Hand corrections: **0**.
- Whole chain with the name guesser (`B`): 18 of 22. The user must fix **4** joints by hand (thigh and shin, both sides), or 2 per side if they pick the bones in the UI. With Rule L: 0.
- Whole chain with the name-free labelling C: 0 corrections on xbot, `F_Running`, `Lola` (22/22); 1 on `Ch29` and `CH29 Breakdance`; **7** on `Archer`/`Rumba` (tip bones tracked); 10 to 16 if the armature is rotated or y-up.
- Not measured and not needed for plain FK: joint limits and hinge behaviour of knees and elbows (Mixamo has no locks or limits; the solver takes them from the joint role, not from the measurement), end joints (`head_end`, `toe_end`, `hand_end` are bones of the same file, not measured separately). Whether the solver result is better with this description was not tested.

## 6. Weak spots in my own work

- Mixamo is the easy case. A strict 22 everywhere says the measurer is invariant here, not that the ranking works in general.
- Truth for other characters is built from the xbot truth by name suffix. It is the same skeleton, so the same truth is right by construction. I did not look at the meshes.
- I ran each variant once. The depsgraph is deterministic (first report, section 5), so I did not repeat.
- "Animation unchanged" is shown for pose, keys, evaluated matrices, frame and object matrix. Not shown: the UI, undo, bone selection state.
- The animated tests only use the first and one later frame of each clip; frame changes inside the measurer are not part of the design and were not tested.
- Rule M and Rule L were found on Mixamo and the other 8 rigs were then used to check for losses. Rule L's score on the doll was not predicted. Neither rule was tested on a rig I had not already read results for. Rule M's extra pairs were not checked for correctness.
- C numbers use `label.py` as written; I changed nothing in it.
- The first agent's A scoring maps truth bones by `score.map_truth_bone`; for other characters I fed it names built by suffix, and checked A and in-list = 22 only through that path.
