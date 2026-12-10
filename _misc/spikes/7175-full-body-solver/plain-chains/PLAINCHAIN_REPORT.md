# Plain chains: can a user drag-pose a rig that has no control rig?

8 December 2026. Spike record. Question: can a user drag-pose a rig that has only plain bones (a hand-built chain, a meta rig, a game skeleton) with nothing to set up?

Short answer from these tests: the solver and the write-back work on plain bones (sub-millimetre drag fit, no pin drift while dragging, exact keys). Three things do not work: a bone whose location was moved by hand is snapped back on the first press (up to 49 mm of mesh), keys on Euler bones past 180 degrees spin between keys (70 to 1760 mm), and a pin holds only while dragging (a foot slips 12 to 45 mm between two keyed poses). One more fact: a perfectly straight chain dragged exactly along its own axis does not move at all.

All numbers below were measured here. File names are in `results\` unless noted. Kit = the frozen puppet kit (v3), copied unchanged into `code\` (`puppet.py`, `rigtools.py`, `solver\`). Everything else is in `scripts\`.

## 0. What was built and how it was run

- Run command for every test: `run.sh` (bforartists.exe `-b --factory-startup -t 1`, fresh user resources on D:, no autoexec, no window).
- Subjects (built by `scripts\build_subjects.py`, files in `blends\`, build checks in `build_<S>.json`):

| Subject | What | Bones | Verts | Rest mesh check |
|---|---|---|---|---|
| A | Light biped, plain deform skeleton copied from the Mixamo file (hierarchy, rest matrices, rotation modes, weights), no constraints, no drivers, no control bones | 25 | 666 | 0.0002 mm vs the source mesh coordinates, 0.021 mm vs the source rig's own evaluated rest mesh, weight difference 0.0, bone matrices within 0.0003 mm (`build_A.json`) |
| B | The fitted Rigify human meta rig that is in the Rigify file (so it is fitted, not generated), bound to the same light biped mesh with Blender's automatic weights, no rig generated | 29 | 666 | 0.0002 mm vs the source mesh coordinates, bone matrices within 0.002 mm (`build_B.json`) |
| C1 | 3-bone arm, straight, 0.30 + 0.28 + 0.12 m, tube mesh, automatic weights | 3 | 230 | 0.0 mm |
| C2 | 6-bone tail, straight, 6 x 0.15 m | 6 | 446 | 0.0 mm |
| C3 | 2-bone lamp arm, rest bent about 40 degrees, 2 x 0.4 m | 2 | 158 | 0.00006 mm |
| C4 | Y: root bone 0.25 m with two 3-bone limbs of 0.25 m, 45 degrees up and out | 7 | 546 | 0.0001 mm |

Notes on the subjects: the source meshes had a Subsurf modifier; mine have none (armature modifier only, 666 base vertices). Every subject has 0 constraints and 0 drivers. A and B copy the rotation modes of the source bones (A: all quaternion; B: quaternion and YXZ bones). C bones are quaternion and connected.

- Hardware speed: the solver takes 8 to 14 ms per mouse move headless (`t2_fit_*.json`, `ms_per_move`). This excludes the write.
- One change to the kit's behaviour, in my own code only (`scripts\plain.py`, class `PlainRig`): the kit's format has a "translate" control and an "fk" control per joint, and the translate item overwrites the rotation of the same bone. A plain skeleton has one bone that needs both (the root). `PlainRig.plan` writes the root bone's rotation and location through one existing "ik_target" item. Section 1 and the table show what the frozen format gives without it ("strict" map).

## 1. Summary table

All numbers in mm unless marked. "Max" is the worst of the runs. Result files in brackets.

| Test | A biped | B meta rig | C1 arm | C2 tail | C3 lamp | C4 Y |
|---|---|---|---|---|---|---|
| 1 Setup: map generated from bones, hand input | none (0.2 ms) | none | none | none | none | none |
| 1 Pieces guessed or unknowable | 9 kinds (section 3) | 9 | 9 | 9 | 9 | 9 |
| 1 Kit format expresses it | with 1 workaround (root) | same | same | same | same | same |
| 2 Drag fit, 12 targets from rest, anchor pinned: target miss on the rig, max (median) | 0.45 (0.33) | 0.45 (0.33) | 0.80 (0.61) | 0.38 (0.23) | 0.81 (0.50) | 0.47 (0.33) |
| 2 Solved puppet vs real bones after write-back, max joint distance | 0.0021 | 0.0021 | 0.0001 | 0.0002 | 0.0002 | 0.0003 |
| 2 Same from 14 user-posed starts: target miss max | 0.43 | 0.44 | 1.09 | 0.27 | 0.74 | 0.48 |
| 3 Touch, 20 starts x every joint, worst mesh move | 48.5 | 48.5 | 0.0004 | 0.0002 | 0.0002 | 0.0004 |
| 3 ...same without the starts that moved a bone's location | 0.0003 | 0.0004 | 0.0004 | 0.0002 | 0.0002 | 0.0004 |
| 3 Touch with the kit's frozen format (strict map), worst | 78.7 | not run | 597.2 | not run | not run | not run |
| 4 Pinned point move during drag (rig): foot/limb pinned, hand or root dragged | 0.004 / 0.004 | 0.005 / 0.002 | n/a | n/a | n/a | 0.019 (limb end drag), 0.275 (root drag) |
| 4 Pinned point slip at in-between frames, 2 keyed poses (small move) | 12.3 (poses differ 159) | 12.4 (161) | 0.00 (base pin) | 0.00 (base pin) | 0.00 (base pin) | 11.1 (723) |
| 4 Same, hips down 287 mm | 44.3 (295) | 44.8 (295) | n/a | n/a | n/a | n/a |
| 5 Drag middle: mid miss max; hand/end moved | 0.14; hand 166 | 0.14; hand 166 | 0.41; end 180 | 1.4; tip 90 | 0.31; head 240 | 2.4; end 149 |
| 5 Drag root, nothing pinned | all 30 joints move 80 | all 40 move 80 | end 100 of 100 | end 100 of 100 | end 80 of 80 | end 100 of 100 |
| 6 Keys after save and reload, joints / mesh, max | 0.000000 / 0.000000 | same | same | same | same | same |
| 6 Keyed pose vs solved puppet at the key frames | 0.0006 | 0.0006 | 0.0002 | 0.0001 | 0.0001 | 0.0002 |
| 6 Euler bone keyed past 180 deg, then touched and re-keyed: in-between mesh error, max | 191.6 (forced XYZ bone) | 1759.7 (YXZ bone) | 804.0 | 604.1 | 1517.6 | 1003.0 |
| 6 Same with quaternion bones | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

Reading notes:
- Row "Touch": the three non-zero entries of A and B come only from starts where a bone's location was moved by hand (section 4). C bones are connected, and a connected bone's location has no effect in Blender (checked: mesh move 0.0 mm, `logs\` of `chk_connected_loc.py`), so C starts could only move the root's location, and that is written back exactly.
- Row "Strict": A 78.7 and C1 597.2 come from starts that rotate the root bone, or turn a bone past 180 deg on C1's root. Explained by defect 5.2 of the findings (see section 6).
- Row "slip, base pin" for C1, C2, C3: the pinned joint is the root joint, which never moves. This tests nothing about slip. It is stated for completeness.
- C4's slip uses a keyed second pose made by dragging the limb A end 723 mm while limb B is pinned. Its first version dragged the root and the target was out of reach (miss 99 mm), so it was replaced.

## 2. Test 1: setup effort, subject by subject

Function: `auto_map()` in `scripts\plain.py`. It reads only the armature (deform bones, parents, head, tail) and writes a format-2 map: one joint per deform bone at the bone head (control = read bone = deform bone, gain 1), one tip joint at the tail of every leaf bone, `mesh_follow` for every deform bone, `fk` for every joint, no limbs, no scenarios, no roles. It takes 0.1 to 0.2 ms and loads in the kit for all six subjects (`t1_describe_<S>.json`). Rest joints match the bones to 0.00006 mm.

Counts (`t1_describe_*.json`): A 25 bones, 30 joints (5 tips); B 29 bones, 40 joints (11 tips); C1 3 bones, 4 joints; C2 6, 7; C3 2, 3; C4 7, 9. Every subject has exactly one root bone (A `Hips`, B `spine`, C1 `upper`, C2 `tail1`, C3 `arm1`, C4 `root1`).

Does the kit's format express the subject? Yes for the solver and writer, with these gaps (all met in the runs):
1. One bone cannot be both an fk joint and the translate control. With the frozen format the root bone's rotation is lost on every write (A fit miss up to 56 mm anchor-pinned and 126 mm unpinned; C1 up to 491 mm; C3 up to 555 mm; `t2_fit_*_strict.json`). I worked around it in my own code (section 0).
2. `size` is "root height above the ground joints / ratio". A chain lying flat has no height. The scale is set from the bounding box instead (0.54 x diagonal, a guess).
3. The kit's own `check` and rig tests need five biped scenarios and four roles. `run_headless.py check` stops with `KeyError: 'reach'` on A and on C1 (`logs\kitcheck_A.log`, `logs\kitcheck_C1.log`). I did not run the kit's rig-level tests; I wrote tests that call the kit's `Rig`, `DragSession` and solver directly.
4. Pinned parts are part ids in the map. Which part to pin is chosen by the tester (`scripts\subjects.py`), not read from the bones.
5. One root only. All six subjects have one. A rig with two root bones was not tested.

## 3. What had to be guessed or could not be known (from `t1_describe_*.json`, same nine items for every subject)

1. Root: the one deform bone with no deform parent. Certain here (one root each). A second root would break the format.
2. Joint kind: every bone head is a ball joint (3 axes). A hinge (elbow, knee, lamp joint) cannot be told from bones alone.
3. Joint limits: none. Plain bones store no limits.
4. End of chain: every leaf bone gets a tip at its tail. A has 5 leaf bones; B has 11, and 6 of them are not limb ends (`breast.L/R`, `pelvis.L/R`, `heel.02.L/R`); A's `HeadTop_End` carries weight sum 0.0 (a marker). The description cannot tell a real end from a marker. Weight sums per leaf are in `t1_describe_*.json`.
5. Limbs: none declared. Which bone chains are limbs (and their order) is not in the bones. No pole, no swivel rule.
6. Roll: ignored (only matters for limits and hinge axes, which are not used).
7. Up and forward: guessed +Z and -Y.
8. Pins: one part per leaf bone, default none. Where a pin makes sense (a foot, a base, a tail root) is a choice of the animator. In my tests the tester named the foot parts for A and B, the base for C and limb B for C4.
9. Size: derived from the bounding box (the kit wants a height).

Not knowable from the bones, and shown by tests below: bend direction of a hinge (lamp), which joints may not bend backward, which end is anchored, how far the user wants a bend spread.

## 4. Test 2: drag fit

Method: from the rest pose, 12 random targets inside reach (25 to 92 % of the chain from a mount joint; mount = shoulder for A and B, the root for C), 30 moves each along a smooth path, then release (fit = write until settled). Seed 11. Two cases per subject: anchor pinned (both feet for A and B; the base joint for C) and nothing pinned (root softly held by the solver).

Measured on the real bones after write-back (`t2_fit_<S>.json`): miss of the dragged end, and the distance of every solved puppet joint to the real bone.

| Subject | Reach | Miss max (median), pinned | Miss max, nothing pinned | Puppet vs bones max | Fit angle max (deg) | Not settled |
|---|---|---|---|---|---|---|
| A | 591 mm | 0.45 (0.33) | 0.37 | 0.0021 | 0.019 | 0 of 12 |
| B | 591 | 0.45 (0.33) | 0.38 | 0.0021 | 0.026 | 0 |
| C1 | 700 | 0.80 (0.61) | 0.78 | 0.0001 | 0.013 | 0 |
| C2 | 900 | 0.38 (0.23) | 0.38 | 0.0002 | 0.011 | 0 |
| C3 | 800 | 0.81 (0.50) | 0.79 | 0.0002 | 0.022 | 0 |
| C4 | 1000 | 0.47 (0.33) | 0.47 | 0.0003 | 0.012 | 0 |

Anchor drift while dragging, pinned case (rig, max): A 0.0038, B 0.0032, C1 0.008, C2 0.0038, C3 0.0081, C4 0.0047 mm.

From user-made posed starts (14 starts each: single and multi-bone rotations made with the bones' own rotation mode, pose read back from the rig, `t2b_fit_posed_<S>.json`): miss max A 0.43, B 0.44, C1 1.09, C2 0.27, C3 0.74, C4 0.48 mm; puppet vs bones max 0.0015 mm or less.

Frozen-format run (strict map, root lost): A anchor-pinned miss on the rig up to 56.4 mm (median 34.0), unpinned up to 125.6 mm; C1 up to 490.7 mm; C3 up to 555.4 mm (`t2_fit_A_strict.json`, `t2_fit_C1_strict.json`, `t2_fit_C3_strict.json`). The puppet itself still reaches within 0.8 mm, so the error is in the write.

## 5. Test 3: touch

Method (`scripts\t3_touch.py`): 20 start poses per subject, made the way a user would (`plain.user_starts`): rest; 6 single-bone rotations 15 to 70 deg; 3 four-bone poses; 3 starts with one unconnected bone's location moved 20 to 50 mm (for C, which has no unconnected bones, the root bone's location instead); 4 rotations of 180, 190, 200, 270 or 350 deg; plus 2 root rotations (+30 about z, -35 about x) and a root move of 40 mm. For each start, press with no movement on every joint (30 to 4 joints), release (fit), measure the largest vertex move of the evaluated mesh. Two pin variants (nothing pinned, anchor pinned): same numbers.

| Subject | Worst, all starts | Worst without location-moved starts | Location-moved starts | 180+ deg starts | Root-rotated starts |
|---|---|---|---|---|---|
| A | 48.53 | 0.0003 | 48.5, 42.2, 26.7 | 0.0001 to 0.0003 | 0.0002 |
| B | 48.53 | 0.0004 | 48.5, 37.4, 22.3 | 0.0000 to 0.0003 | 0.0002 |
| C1 to C4 | 0.0004 | 0.0004 | 0.0 (root only) | 0.0000 to 0.0004 | 0.0002 |

The location-moved starts lose almost exactly the moved distance (49 mm, 42 mm, 27 mm). A read-and-write with no solver gives the same number (`read_write_only_mesh_mm` in `t3_touch_A_merged.json`), so it is the write, not the solver. The kit writes a rotation-only value for every joint (location of an FK joint set to zero), as in defect 5.1. A subject with unconnected bones loses a hand-made location offset on the first press. The tool cannot hold an offset between a child bone and its parent.

Past 180 degrees: the pose on screen is not changed by a touch (mesh at the frame, 0.0003 mm). The damage is on the keys (section 8).

## 6. Test 4: pins

### 6.1 Pins while dragging (`t4_pins_<S>.json`)

12 targets per job. A and B: left foot part = ankle, toe base, toe end and tip (and heel marker for B), held in position; the ankle orientation is also held. C4: limb B (B2, B3, B3 tip).

| Job | Subject | Pinned point moved, puppet during drag, max | Pinned point moved, on the rig after fit, max | Target miss max (median) |
|---|---|---|---|---|
| One foot pinned, other hand dragged | A | 0.0625 | 0.0037 | 0.50 (0.31) |
| | B | 0.0675 | 0.0052 | 0.50 (0.32) |
| One foot pinned, hips dragged (mostly down, 40 to 140 mm) | A | 0.0034 | 0.0035 | 0.67 (0.60) |
| | B | 0.0023 | 0.0024 | 0.67 (0.60) |
| Both feet pinned, hand dragged | A / B | 0.0041 / 0.0027 | 0.0038 / 0.0028 | 0.52 (0.36) both |
| Both feet pinned, hips dragged | A / B | 0.0073 / 0.0048 | 0.0073 / 0.0049 | 2.9 (1.2) both |
| Limb B pinned, limb A end dragged | C4 | 0.0186 | 0.0185 | 5.84 (0.35); 1 of 12 over 5 mm |
| Limb B pinned, root dragged | C4 | 0.275 | 0.275 | 101.6 (40.1); 11 of 12 over 5 mm |

The C4 root drag: the root can only move while limb B holds, and the rest limb is 92 % extended (distance from the root to B2 is 460 mm of a maximum 500 mm). 6 of the 12 targets are within 98 % of the maximum reach; on those the miss is 34.8 mm max (median 13.8 mm) and the pinned limb moves 0.13 mm. Every target stops short because the chain is near full extension. Section 5.12 of the findings (targets near or beyond reach) is the likely explanation; I did not isolate it.

### 6.2 What the keys hold between two keyed poses (no IK on these rigs)

Method (`scripts\t6_keys.py`): drag a hand to a first target with the foot pinned, key every control at frame 1; then from the keyed pose drag the hips down and forward with the same foot pinned, key at frame 21. Evaluate the 19 in-between frames with default Bezier interpolation. Slip = largest distance of any pinned joint from its frame 1 position.

| Subject | Second pose | Poses differ by (max joint) | Pinned slip at in-between frames, max | Worst frame, joint | Slip at key 21 |
|---|---|---|---|---|---|
| A | hips (0.03, -0.04, -0.10) m | 159 mm | 12.25 | 11, ankle | 0.003 |
| A big | hips down 0.287 m | 295 | 44.30 | 10, ankle | 0.004 |
| B | same as A | 161 | 12.40 | 11, heel tip | 0.002 |
| B big | same as A big | 295 | 44.75 | 10, heel tip | 0.002 |
| C4 | limb A end dragged, limb B pinned | 723 | 11.08 | 11, B3 tip | 0.002 |
| C1, C2, C3 | end dragged to a second target, base pinned | 506, 650, 578 | 0.00 | the root joint | 0.001 to 0.005 |

At the keyed frames the pin holds to 0.002 to 0.005 mm. Between them nothing holds it: it slips up to 12 mm for a 160 mm pose change and 44 mm for a 295 mm one. (C1 to C3 pin the root joint, which never moves, so their 0.00 says nothing about a held part.) A pin is a solver constraint while dragging only. There is no IK constraint on these rigs to carry it into the animation.

## 7. Test 5: push and pull (`t5_pushpull_<S>.json`, `t5b_tail_bend*.json`)

A and B (elbow target moved 180 mm on 4 arcs around the shoulder; hips moved 80 mm in 5 directions):
- Elbow dragged, feet pinned: miss 0.14 mm; the hand moves 166 mm (it follows rigidly); the root 0 to 1 mm; 18 to 22 of 30 joints (A) move over 1 mm, 22 to 30 of 40 (B). Bend spread (A, one arc): hips 3.4, spine 7.6, spine1 4.4, spine2 3.2, shoulder 5.1, upper arm 4.5, forearm 11.2 deg, and 0.7 to 3 deg in both legs. The body leans to give the elbow its target. Pinned feet move 0.0007 mm.
- Elbow dragged, nothing pinned: 29 to 30 of 30 joints move over 1 mm (the whole body follows). Miss 0.13.
- Hips dragged, feet pinned: miss median 2.9 mm, max 4.4; the hands move 79 to 80 mm with the hips; feet 0.011 mm.
- Hips dragged, nothing pinned: miss 0.00; all joints move 80 mm (the body translates rigidly).

C chains (`t5_pushpull_C*.json`):
- Middle dragged on a 35 degree arc (root pinned): C1 miss 0.41, end moved 180 mm, bend upper 34.9 and fore 34.9 deg. C3 miss 0.31, head moved 240 mm. C4 miss 2.4, end 149 mm.
- C2 tail, mid joint (`tail4`) dragged 90 mm, root pinned: miss 1.4 mm, tip moves 90 mm. Bend in tail1 to tail4 is 10.3, 27.5, 10.1, 27.3 deg; tail5 and tail6 do not bend. The bend alternates between joints because the dragged joint keeps its press orientation (solver rule `hold_dragged`). With the root free the root moves 15 mm and the bends are 7.8, 10.7, 10.7, 7.9 deg.
- C2 tail, tip dragged to a target inside reach, root pinned (`t5b_tail_bend.json`, bend deg tail1 to tail6): to 0.95 L at 20 deg: 3.1, 4.4, 10.8, 13.8, 12.5, 7.4 (total 52); to 0.85 L at 45 deg: 1.0, 12.1, 20.5, 23.5, 20.0, 11.2 (88); to 0.70 L at 60 deg: 1.6, 14.9, 28.8, 34.9, 29.8, 16.5 (126); to 0.50 L at 90 deg: 3.9, 23.3, 40.2, 46.5, 37.4, 19.5 (171). Miss 0.2 mm each. The bend is bell-shaped: the base and the tip joints bend least and the middle most. Root free gives the same numbers within 0.4 deg (the solver holds the root).
- A hand-supplied share group (the six tail joints share the bend evenly, `t5b_tail_bend_share.json`) makes the bend equal (5.8 to 28.6 deg per joint) but the tip then misses: 31.5 to 179.6 mm with the root pinned, 2.9 to 16.4 mm with the root free. Even bend and reaching an arbitrary point do not go together on one chain.
- Drag root, nothing pinned: the whole chain translates, end moves exactly as much (100 of 100 mm on C1, C2, C4; 80 of 80 on C3).
- Drag the root with the tip pinned (C1, C2, C4; `end pinned`): when the target is exactly toward the pinned tip the chain does not buckle (miss 99.5 to 99.6 mm on C1 and C2); with a 30 mm side offset it works (miss 0.4 to 1.5 mm; C4 0.6 mm). C3's version is not meaningful: only the tip is pinned and the lamp has 2 bones of fixed length (miss 90 mm, geometrically out of reach).
- Pulling beyond reach: tip drags 100 mm sideways from a straight chain at full length miss by 5.5 mm (C2) and 7.0 mm (C1). The targets are 6 and 7 mm beyond the chain length, so this is geometry, not a solver result.

## 8. Test 6: keys

Round trip (`scripts\t6_keys.py` then `scripts\t6_check.py`): two poses made by dragging, keys on every bone channel at frames 1 and 21 (`key_controls`), blend saved, then opened in a new process with `--factory-startup`, no tool code, only evaluation of frames. The file holds 0 text blocks, 0 drivers, 0 constraints. Joint positions (every joint) and mesh vertices at 21 frames were compared with the numbers measured before saving.

| Subject | Joint max diff (mm) | Mesh max diff (mm) | Back to frame 1 and 21 (mm) | Keyed pose vs solved puppet, max joint |
|---|---|---|---|---|
| A, B, C1 to C4, A big, B big | 0.000000 | 0.000000 | 0.000000 | A 0.0006 (0.0012 big), B 0.0006 (0.0013), C 0.0001 to 0.0002 |

Keys are ordinary keyframes. Nothing from the tool is needed to play (`t6_keys_reload_<S>.json`). Keys per file: A 500 keys on 250 curves, B 568 on 284; C1 60 on 30.

Keys past 180 degrees (`t6b_over180_<S>.json`): the user keys a bone at 200, 270 or 400 degrees on frame 21 (rest on frame 1), checks the mesh at every frame, then the tool touches a joint at frame 21 and the controls are keyed again. Touch at frame 21 changes the mesh by 0.0000 to 0.0005 mm. The in-between frames then change:
- Quaternion bones (A, B, C): 0.0 mm. The user's own quaternion was already in canonical sign (Blender's constructor gave w >= 0 for 200 deg), so the test did not create a case with w < 0; that case was not tested.
- Euler bones: B `shoulder.L` (YXZ) 327.5 mm at 200 and 270 deg, 1759.7 mm at 400 deg; the channel changes from 3.49 rad to -2.79 rad. For A, C1 to C4 a bone was forced to XYZ for the test: 89.0 and 191.6 mm (A), 80.0 and 804.0 (C1), 70.0 and 604.1 (C2), 544.9 and 1517.6 (C3), 80.0 and 1003.0 (C4). Section 5.3 of the findings explains this (Euler values written without continuity). The tool never keeps the user's 200 deg.

## 9. Test 7: what a bare chain cannot give that a control rig gives (from the tests only)

1. Foot planted between keys: no. Slip 12 to 45 mm between two keyed poses (section 6.2). The pin lives only during the drag.
2. Pole direction: no pole exists. The side a joint bends to is whatever the pose already leans to. Hips down 50 to 250 mm with both feet pinned: all 24 knees (12 drags, 2 legs, A) bent forward, with the rest pose's own 5.5 deg / 20 mm forward bend, and the same on B (`t7_facts_A.json`, `t7_facts_B.json`). All 24 straight-arm drags (3 off-axis angles x 8 azimuths, A) bent the elbow with the apex back, the side of the 14 mm bend the T-pose arm already has; 0 forward. On an exactly straight chain (C1, C2) the bend plane is the plane of the chain and the drag; the mid joint sat on the side opposite the drag in 8 of 8 azimuths (`bend_side_sweep`). Nothing in the rig says which way is anatomical.
3. Straight chain, drag along its axis: a perfectly straight chain (C1 arm, C2 tail) dragged inward along its own axis to 0.7 of its length does not move: miss 209.6 mm on C1 and 269.5 mm on C2. At 0.5 deg off axis it works (0.8 and 0.4 mm), so the stall is the exact axis only (`t7_facts_C1.json`, `t7_facts_C2.json`). A and B (arms 14 mm off straight) never stalled in 24 drags. This is not in the findings section 5 as a failure (5.13 calls a straight leg a singular pose for drift). It matters for a hand-built chain viewed straight on.
4. Hinge limit: with generated ball joints the lamp head reaches targets outside the plane the lamp bends in (C3, 8 in-plane and 8 off-plane targets 80 to 200 mm out of plane, miss 0.4 to 0.8 mm; `t7_facts_C3.json`). With the hinge typed by hand (axis = world x, ranges typed by hand, `t7b_lamp_hinge.json`) the off-plane targets miss by 91 to 288 mm (they are unreachable for a hinge), and 3 of 8 in-plane targets also miss (56 to 276 mm; bend range typed by hand does not cover them). The format can hold the information, but only by hand.
5. Joint limits: none used, so a joint can bend past what a person or a lamp allows. Not measured with a case where a limit would change a result.
6. A bone offset by hand (location moved on an unconnected bone) is not remembered by the puppet and snaps back on the first press (section 5).
7. Root without a ground: a chain has no ground joint, so the size and the pin choice are guesses (section 3).

## 10. What does not work

- Location offsets of unconnected bones are lost on the first press: 22 to 49 mm of mesh on A and B (`t3_touch_A_merged.json`, `t3_touch_B_merged.json`). Explained by defect 5.1.
- With the frozen format the root bone's rotation is overwritten: touch 67.6 and 78.7 mm on A, up to 597.2 mm on C1 (`t3_touch_A_strict.json`, `t3_touch_C1_strict.json`); drag fit up to 555 mm (C3). Explained by defect 5.2 (the translate control is written with its base rotation) and the format limit in MAP_GUIDE (one control per joint).
- Keys on Euler bones past 180 deg spin between keys: 70 to 1760 mm (section 8). Explained by defect 5.3.
- A pin does not hold between keys: 12 to 45 mm (section 6.2).
- A straight chain does not move when dragged exactly along its axis: 209.6 and 269.5 mm miss (section 9).
- The root drag of C4 with limb B pinned stops short near full extension: 34.8 mm max on the reachable targets (section 6.1). Section 5.12 is the likely cause; not isolated.
- The kit's own `check` stops on a plain map (`KeyError: 'reach'`): the test suite is biped-shaped.
- The even bend of a chain (share group) loses reach (section 7).
- Bend distribution on the tail is bell-shaped with weak base and tip joints and cannot be chosen without a hand-written rule.

Section-5 defects that did not apply, so nothing here explains them or tests them: 5.4 (blended switch), 5.5 (IK target gap and pins), 5.6 (gain), 5.7 (scale), 5.8 (limits copied from Rigify), 5.9 (read clamp), 5.10 (read bone), 5.11 (mode flip), 5.13 (drift), 5.14 (rest-pose prior, absolute write).

## 11. Not tested

- Drift over 200 repeated drags (no plain-chain run).
- The kit's own `check`, `touch`, `pinned`, `memory`, `keep`, `drift` and `magnet` tests (they need the five biped scenarios and four roles; `run_headless.py check` fails on `KeyError: 'reach'` for A and C1).
- Hinge or limit rules beyond the one lamp run (`t7b_lamp_hinge.json`); share groups beyond the tail run.
- Quaternion keys with w < 0 produced by a user (only canonical sign was produced).
- Scale on bones, shear, non-uniform scale; bones with a non-deform parent; two root bones; a bone with several children whose heads are far from its tail.
- A rig with IK constraints (these subjects have none, by design).
- Mesh quality of the automatic weights (B, C), and the puppet-skinned mesh against the rig's mesh (not measured; the numbers in section 4 are bone positions).
- A window, a real modal drag, undo steps, selection behaviour.
- Rotation modes other than quaternion for the C chains outside section 8 (forced XYZ there).
- Pose-bone rotation limits or locks (none on the subjects).
- Two process runs of the same test were not repeated for noise; numbers come from seeded runs (seeds 3, 5, 11, 23, 31, 77 in the scripts).
- The v3 kit folder shows a `__pycache__` directory that my `run_headless.py check` run touched (`check_map.cpython-313.pyc`); the kit's source files were not changed.

## 12. Files

- `scripts\`: `build_subjects.py`, `extract_src.py`, `plain.py` (auto map, PlainRig, helpers), `subjects.py` (tester choices), `t1_describe.py`, `t2_fit.py`, `t2b_fit_posed.py`, `t3_touch.py`, `t4_pins.py`, `t5_pushpull.py`, `t5b_tail_bend.py`, `t6_keys.py`, `t6_check.py`, `t6b_over180.py`, `t7_facts.py`, `t7b_lamp_hinge.py`, `chk_connected_loc.py`; `run.sh`.
- `code\`: unchanged copy of the kit files I used.
- `results\`: `*.json` as named above; generated maps in `results\maps\`; `keys_*.npz` positions saved before the reload.
- `logs\`: one log per run.
- `blends\`: the six subjects, the keyed files.
