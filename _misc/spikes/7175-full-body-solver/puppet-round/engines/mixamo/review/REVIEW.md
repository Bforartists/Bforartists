# Review of the puppet mode v3 engine run: Mixamo control rig, light biped

8 December 2026. Independent check of `v3_engines\mixamo\ENGINE_PUPPET.md`, its map, results and logs, with my own scripts (`review\scripts\`, output in `review\out\`).

How it was run:
- Frozen kit: a byte copy in `review\frozen\` (20 of 20 `FREEZE.txt` lines OK before and after; the kit folder `v3\code\` and the tester's copy `mixamo\code\` also 20 of 20 OK at the end). The kit was used only as the thing under test.
- Rig: a byte copy of `split\rigs\mixamo__biped_light.blend` in `review\rig\` (same sha256 as the source). Never saved. Add-on not loaded.
- Map: a byte copy of the tester's map (`review\rig\map_tester.json`, sha256 a4f445103b8a..., the same hash the tester's result files carry).
- Headless only: `-b --factory-startup -t 1`, own user resources and temp under `review\tmp\`, no autoexec. No other process was touched.
- For diagnosis only: a copy of `puppet.py` with three marked lines (`review\patched\`, off unless an environment flag is set), two map variants with opened puppet limits (`review\rig\map_widefoot.json`, `map_wideall.json`), and test hooks that change the press base of one control. None of them is a proposal to ship; they isolate causes.

Units: mm on the rig's deform bones or the evaluated mesh, unless stated. Character height 1854 mm. The hand drag is 0.06 of height (111 mm) forward, the hips drag 0.05 of height (93 mm) down, as in the kit.

## Verdict

The tester's numbers are right: every headline row reproduces, most to the last digit, with the kit rerun on my copy and with my own loops. The report's reading of them is too kind. The touch test is clean only because the start generator never uses three things an animator uses on this rig every day: the location channels of eight FK controls (spine, neck, head, shoulders, pelvis), the rotation of the body control `Ctrl_Hips`, and the foot roll controls in IK mode. A zero-length drag drops a moved spine, neck, head, shoulder or pelvis control back to zero (30 to 50 mm of mesh), and resets a turned `Ctrl_Hips` to zero while moving its turn into the children (mesh 0.004 mm, but 30 degrees and 67 to 293 mm of control change, and 72 to 88 mm of leg movement at other frames once keyed). Euler controls keyed past 180 degrees flip after any drag (head 506 to 578 mm, whole body 1.6 to 2.0 m at other frames). The hips-drag failure the tester could not isolate has one cause: in those starts the foot hangs short of its IK target (the leg is at full reach), and the pinned foot moves by exactly that gap, 9 to 91 mm. Moving `Ctrl_Hips` by hand, with no puppet, moves the foot by the same amount, so the control rig alone does not hold that pose. Placing the IK target on the foot at press (the kit's own absolute target write, only where the foot is off its target) holds the foot to 0.02 mm and 0.0 degrees, except where foot roll is used, which the map cannot describe. The remembered-pose rows the tester lists as failures are correct behaviour. On this rig the kit is not fit for animator use as frozen; the map is right as far as the format goes.

## What holds

| claim | tester | mine | how |
|---|---|---|---|
| map passes `check`, hinge axes match the rig | 0 problems; elbows 0.085 / 0.081 deg, knees and toes 0.0 | same; knee and elbow axes are the axes `Ctrl_Leg_FK_*` X and `Ctrl_ForeArm_FK_*` Z turn the joint about | kit rerun; `audit.py` |
| switch bone, property and values | `ik_fk_switch` on hand and foot IK controls, 1 = FK, 0 = IK | same: the FK constraint influence of each deform bone is driven by the property directly | drivers read in `audit.py` |
| poles and IK targets | pole Child Of setups as listed | IK constraints: leg target `Foot_IK_target_*` (an MCH bone under the foot roll stack), pole `Ctrl_LegPole_IK_*`, pole angle 90 deg; arm target `Ctrl_Hand_IK_*`, pole `Ctrl_ArmPole_IK_*`, angle 0 (left) and 180 (right); no stretch, 500 iterations | `audit.py` |
| selectable controls | 33 written, 5 not: `Ctrl_Master`, `Ctrl_Foot_01_*`, `Ctrl_FootRoll_Cursor_*` | same: 38 controls with a widget in the visible `CTRL` collection, 33 written | `audit.py` |
| touch, 159 starts | mesh 0.025, rig 0.008, control turn 30.0 deg (pole) | 0.025 / 0.008 / 30.0; my own 48 starts with only rotations and IK moves: 0.000 | kit rerun `out\kit\k_touch.log`; `starts.py` |
| pinned, hand drag | 0.04 within, 0.20 beyond the puppet limits | 0.039 / 0.204 | kit rerun |
| pinned, hips drag | 91.28 within, 88.56 beyond; 19 starts over 1 mm | 91.285 / 88.565; same 19 rows | kit rerun |
| target miss | hand median 0.03, hips median 1.33 | 0.035 / 1.331 | kit rerun |
| keep, FK keys | 23 / 12; legs 0.76 / 0.27 / 0.38; all joints 109.4 / 43.7 / 49.9 | 23 / 12; 0.8 / 0.3 / 0.4; 109.4 / 43.7 / 49.9; keys only: 0.0 | kit rerun |
| drift 200 cycles, no magnet | rest 91.8 / 30.2 / 128.4 / 33.5; crouch 81.7 / 0.35 / 17.0 / 8.4; reach+crouch 394.7 / 0.79 / 19.2 / 8.4 | identical to 0.01 mm with my own loop | `repro.py` |
| magnet is a cache | 12 of 12 bit for bit; off-path 30 mm drifts 102.7 | bit for bit on 4 of 4 of mine; solver alone 0.80 / 25.9 (rest hand / hips); off-path 30 mm: 102.7 (rest), 102.8 (crouch); tour cap 24: 3.25, first return off the start at 27 | `repro.py`; kit rerun |
| rig drift | 81.7 / 17.0, 1 and 400 re-reads | same | kit rerun |
| FK fit | joint max 0.004 | 0.004 mm, 0.02 deg, 10 solved poses, settled in 2 to 3 updates | `repro.py` |
| IK fit as found | 1.00 mm, reach does not settle | kit rerun 1.00; my cold fit 0.68 max; reach and knee poses still change 0.17 to 0.33 mm at update 10 | `repro.py` |
| foot hold | IK 0.049, FK 20.4, FK retimed 20.5, FK + generated keys 0.004 | IK 0.048, FK 20.43 (own loop); kit rerun identical | `repro_hold.py` |
| no stretch on this rig | nothing to switch off | `use_stretch` False and `ik_stretch` 0 on all 4 chains | `audit.py` |

## What changes (my number against the tester's)

| item | tester | mine |
|---|---|---|
| touch from user poses | 0.025 mm worst, "clean" | 0.025 on the kit's starts. On starts the kit never builds: an FK control moved (8 controls have free location): 30.0 to 50.4 mm of mesh on every touch; `Ctrl_Hips` turned: mesh 0.004 but the control's 30 deg turn is reset to 0 and moved into `Ctrl_Hips_Free` and `Ctrl_Spine` (30 deg each), `Ctrl_Hips` location changes up to 67 mm, arm poles 147 to 293 mm |
| unwritten controls in touch | 6 starts, 0.0001 mm | those 6 starts are built in FK mode, where the foot helpers do nothing (0.01 mm effect, `audit.py`). In IK mode they move the foot 139 mm (`Ctrl_Foot_01` 20 deg) and 143 mm (`Ctrl_FootRoll_Cursor` 50 mm). Touch from IK starts with them used: 0.000. A hips drag after them: 0 to 54.8 mm (see cause 1) |
| hips drag, pinned foot moves 24 to 91 mm after a foot IK target moved: "a guess, leg at full reach" | not isolated | the foot hangs short of its IK target by 9.2 / 14.8 / 12.0 / 147.3 mm (fwd / back / side / down); the pinned foot moves 9.27 / 14.83 / 12.05 / 91.28 mm (the down case is capped by the 93 mm hips move). The rig alone, `Ctrl_Hips` moved down 93 mm by hand: 9.3 / 14.8 / 12.0 / 92.7 mm. Target pulled down 37 mm and 74 mm: gap 36.1 and 73.2, foot moves 36.12 and 73.19 |
| remembered pose "still used" after 2 edits | 2 of 7 failed | correct behaviour: both edits (`Ctrl_Foot_01_Left` turned, `Ctrl_FootRoll_Cursor_Left` moved) change nothing in FK mode, which is where the kit runs this test. In IK mode the same edits move the rig 139 and 25 mm and the pose is re-read (8 of 8 edits right in IK, 8 of 8 in FK) |
| keep: "whole body 44 to 110 mm at frames 5, 11, 16" | animator table: keys made by a hand drag change other frames | frame 11 is the drag itself (hand moved 111 mm, the spine bends, the head and other hand follow); frames 5 and 16 move 40 to 50 % of that because the new key at 11 changes the curve. Legs 0.1 to 0.8 mm. By design, not damage. Real damage in keep is elsewhere: `Ctrl_Hips` keyed turn, legs 72 / 88 mm at frames 5 / 16; Euler past 180 deg, 0.5 to 2.0 m |
| hips miss 49.4 mm "from a foot turn on X (as on Rigify's foot Y)" | about the long axis | X is the pitch axis on this rig (toes up 30 deg, foot pitch +17 deg against -13 at rest). The puppet's ankle limit (box x 0.8 rad, copied from the Rigify table) stops the crouch. With the foot box opened to 1.6 rad: miss 1.33 mm |
| hips skeleton misses 85.7 and 31.4 mm (combined IK, keyed IK) | listed | keyed IK: the same ankle limit (wide foot map: 0.36 mm). Combined IK 1: another puppet limit (all limits opened: 0.40 mm; ankle box alone does not do it) |
| hand misses 15.2 mm (hand IK target moved out) | listed | the same gap cause on the arm: target 147.6 mm out of reach; absolute target write: 0.03 mm |
| foot hold, FK + generated keys | 0.004 mm | 0.004, but after retiming key B to frame 30 the generated keys slip 107.05 mm (in the tester's own `t4_foot_hold.json`, not in the report; Rigify's file holds 103.2, also unreported) |
| Euler flips | not checked | they happen: see new defect N3 |
| "IK on twisted or back-bent joints" | not isolated | in `keep` mode the relative write keeps them: touch 0.000, hand drag 0.03 to 1.63 mm (elbow bent and twisted 60/60), elbow pole moved to the front (hand clamp 111 deg) 0.18 mm. Back-bent joints break drags through the read clamp (49 mm knee, 10 mm elbow). The damage the earlier review saw appears when the write mode flips a limb: 95 to 273 mm (N6) |

## Causes of each failure

1. **Hips drag moves a pinned foot (IK, foot target moved).** The rest leg is bent only 5.5 deg, so it is at 99.9 % of its reach. Any start that moves the target away from the hip (target down, forward, back, sideways; `Ctrl_Hips` raised 10 or 30 mm, turned 30 deg; foot roll sideways; `Ctrl_Foot_01` turned -20 deg) leaves the leg straight and the foot short of `Foot_IK_target_*`. The rig reads that pose fine (touch 0.000). The puppet pins the foot where it is. The relative write keeps the IK target where it was (its offset from the foot includes the gap). When the hips go down, the rig's IK reaches further and the foot drops onto its target. Foot move = gap in every case (table below). The control rig alone does the same: the guess "full reach on a non-stretching IK" is right, and the pose is not one the rig holds under any hips move. The tool cannot keep the foot with a relative target write.

   | start (IK) | gap foot to IK target at press | pinned foot moved, hips drag | rig alone, `Ctrl_Hips` down 93 mm | absolute target where off: foot / turn / zero-drag rig |
   |---|---|---|---|---|
   | target down 148 mm | 147.3 | 91.28 | 92.7 | 0.02 / 0.0 deg / 0.03 |
   | target down 37 mm | 36.1 | 36.12 | 36.1 | 0.02 / 0.0 / 0.04 |
   | target forward 148 mm | 9.2 | 9.27 | 9.3 | 0.02 / 0.0 / 0.04 |
   | target back 148 mm | 14.8 | 14.83 | 14.8 | 0.02 / 0.0 / 0.07 |
   | target sideways 148 mm | 12.0 | 12.05 | 12.0 | 0.02 / 0.0 / 0.04 |
   | `Ctrl_Hips` raised 10 mm | 9.0 | 9.06 | | 0.02 / 0.0 / 0.04 |
   | `Ctrl_Hips` turned Z 30 deg | 49.6 | 49.63 | 49.6 | 0.02 / 0.0 / 0.04 |
   | foot roll cursor sideways 50 mm | 36.5 | 36.49 | 36.5 | **45.54 / 29.8 deg / 25.0** |
   | `Ctrl_Foot_01_Left` turned -20 deg | 54.8 | 54.80 | 54.8 | **56.84 / 20.0 deg / 8.5** |
   | kit's `combined_ik_0` | 94.2 / 66.8 | 88.56 | | 0.02 |

   Moving the target by the gap alone holds the ankle (0.02 mm) but turns the foot 3 to 32 deg, because the IK foot aims at `Ctrl_Foot_01_*`, a child of the target control. Only a full placement (position and orientation from the foot joint) holds both. With foot roll in use, the absolute write ignores the roll stack and is worse than the frozen write.

2. **Knee control turned 30 deg on X (back-bent) or Z (off its hinge).** The puppet reads the knee clamped (24.5 deg and 30 deg dropped). Its read pose is then 229 mm (X) and 243 mm (Z) away from the rig at the toe. The relative write keeps the controls as found, but the solver's change of thigh and knee is composed onto a leg in a different configuration, so the same change moves the rig's foot: 82.6 and 23.9 mm. A natural bend of 30 deg reads within 0.1 mm and the foot holds (0.01 mm). Kit cause (read clamp plus relative composition), shared with Rigify.

3. **Foot turned 30 deg.** On this rig it is the pitch axis (toes up). The ankle starts 30 deg from neutral; the crouch needs more ankle bend than the 45.8 deg box (0.8 rad) the map copied from the Rigify table allows. Opened limits: 49.4 to 1.33 mm. The rig has no ankle limit of its own; the limit is a puppet choice. The "within limits" split (clamp 0.0 deg) cannot see a start that is near a limit.

4. **Keep, other frames.** See the table above: the change at 5 and 16 is the interpolation of the drag's own key. Not a failure.

5. **Memory, "remembered pose still used".** The state key includes every puppet joint as the rig evaluates it. An edit that does not move any joint (foot helpers in FK) leaves the key equal, and using the remembered pose is then right (rig moved 0.0005 mm). The kit's memory test runs from `rest_fk` but finds its "unwritten controls" with the rig in its stored state, which is IK. That is a test artefact.

## New defects

| # | defect | number | kit or rig | evidence |
|---|---|---|---|---|
| N1 | The relative write sets the location of every FK control to zero (`write`: translation only for IK targets, poles, translate). 8 written controls have free location: `Ctrl_Hips_Free`, `Ctrl_Spine`, `Ctrl_Spine1`, `Ctrl_Spine2`, `Ctrl_Neck`, `Ctrl_Head`, `Ctrl_Shoulder_Left/Right` | touch: 50.0 (pelvis, spine), 30.0 (chest), 40.0 (neck, head, shoulder) mm of mesh; hand drag misses by the same 30 to 50 mm; keyed: whole body 201 mm at the drag frame against 157 | kit. Rigify's mapped FK controls also have free location (all but hands and feet), never tested | `starts.py` group `loc`; patched copy that keeps the press location: 0.000 mm and hand miss 0.03 to 1.48 |
| N2 | The translate control's rotation is set to zero (`write`, translate branch: rotation = rest). `Ctrl_Hips` is the body control an animator turns | touch: mesh 0.004 but `Ctrl_Hips` 30 deg reset, up to 67 mm location change, arm poles 147 to 293 mm; keyed body turn 0 to 60 deg, hand drag at 11: legs 71.5 / 87.8 mm at frames 5 / 16 (FK), 27.1 / 21.8 (IK) | kit. Rigify's `torso` rotation is free too, never tested | patched copy that keeps the press orientation: touch 0.000, legs 0.42 / 0.59 and 0.13 / 0.18 |
| N3 | Euler controls are written with `to_euler` without the previous value. A keyed channel past 180 deg is written in -180..180 at the drag frame, so the curve turns the long way | `Ctrl_Head` Z keyed 170 to 200, hand drag at 11 (the head control was not dragged, only rewritten): key at 11 becomes -175, head 506 / 578 mm at frames 5 / 16. `Ctrl_Hips_Free` Z 0 to 400 (a turn): 1609 / 2023 mm. `Ctrl_Hips` 0 to 400 with N2 patched: 1413 / 1779 mm. A twist of 120 deg on one axis is kept (Blender picks the closer decomposition) | kit. All 22 FK controls here are Euler; Rigify has two (head XYZ, shoulders YXZ) | `keep_euler.py` |
| N4 | The relative IK target write keeps a gap between a limb end and its IK target. On a rig without stretch the end then jumps onto the target when the limb gets closer | 9 to 91 mm pinned foot; 15.2 mm hand miss | kit rule; this rig exposes it (no stretch, legs at 99.9 % reach at rest) | `gapfix.py`, `armgap.py` |
| N5 | A switch at an in-between value is written as the nearest mode only; the other chain is not moved | switch 0.5: hand drag misses 58.1 mm, hips drag moves a foot 7.9; 0.3: 21.7 / 27.5; 0.7: 35.9 / 7.0. Touch 0.000 | kit | `starts.py` group `switch` |
| N6 | Write modes that flip a limb use the absolute write (known open item 2), with large damage on this rig's twisted or back-bent limbs | FK forearm bent 40 and twisted 60 to `ik`: mesh 94.7; FK elbow back 25 to `ik`: 140.0; FK knee back 20 to `ik`: 136.0; IK arm pole in front to `fk`: 272.5 (hand 83 deg). Straight, bent and wrist-only poses: 0.07 to 0.12 | kit, rig exposes it | `memflip.py` |
| N7 | Test generator blind spots: unwritten-control starts only in FK; no FK control moved; translate control never turned; no switch in-between or mixed; touch looks only at the current frame (it cannot see keys or Euler curves); the within/beyond split misses starts near a limit | the rows above | kit tests | `rig_tests.py` lines 141 to 163 |
| N8 | FK foot hold with generated keys slips after retiming | 107.05 mm (tester's file), Rigify 103.2 | kit | `t4_foot_hold.json` |

Not defects, measured: mixed modes (arms FK and legs IK, and the reverse) behave like pure modes (hand miss 0.05 to 0.10, feet 0.00 to 0.02). Scale is never written (kept). Pole rotation is reset to its base (no effect on any bone).

## The map, checked by posing

| item | map | check | verdict |
|---|---|---|---|
| hips joint, FK | `Ctrl_Hips_Free` | turns pelvis and legs about the waist, not the spine. Written together with the spine controls and the translate correction it gives the root rotation within 0.004 mm. An animator turns the whole body with `Ctrl_Hips`; the tool never keys rotation there and resets it (N2) | right for the deform result; the double control is not expressible |
| body control | `Ctrl_Hips`, anchor hips | head at the hips head; moves the whole body | right for location |
| spine, neck, head, clavicles, arms, legs, toes | `Ctrl_*` FK controls | each turns its own deform bone only (0.002 to 0.005 mm); location of 8 of them moves the body 50 mm per 50 mm, which the format cannot hold (N1) | right controls |
| knee, elbow kind | hinge, `chain_normal` | axis 0.0 / 0.08 deg off the control's bend axis. The rig's knee and elbow controls turn freely about all 3 axes (no locks, no limit constraints) | right as far as a hinge can be |
| ankle, wrist | ball | foot and hand controls turn about 3 axes | right |
| limits | copied from the Rigify table | the rig has no joint limits on FK controls. The ankle box caused the 49.4 and 31.4 mm misses | guesses, not rig facts |
| IK targets | `Ctrl_Foot_IK_*`, `Ctrl_Hand_IK_*` | the animator's controls. The leg's real IK target is `Foot_IK_target_*`, under a foot roll stack under the control | right control; the stack is not expressible |
| poles | `Ctrl_LegPole_IK_*`, `Ctrl_ArmPole_IK_*` | the IK constraints' pole targets | right |
| switch | `ik_fk_switch`, 1 FK, 0 IK | drives the FK constraint influence directly; a float, not a toggle | right; in-between not expressible (N5) |
| toe in IK | `Ctrl_Toe_IK_*` as `extra` | turns the toe in IK | right |

Every selectable control the map does not write, and channels of written controls it does not write:

| control or channel | what it does | used before a drag: what happens |
|---|---|---|
| `Ctrl_Master` (move, turn) | world root, moves everything | pose re-read, touch 0.00 (memory test, both modes) |
| `Ctrl_Foot_01_Left/Right` (turn X only) | ball pivot of the IK foot; IK only (FK effect 0.01 mm) | touch 0.000. Hips drag: +20 deg 0.02 mm; -20 deg lifts the foot off its target, 54.8 mm |
| `Ctrl_FootRoll_Cursor_Left/Right` (move X, Z) | foot roll; IK only | touch 0.000. Hips drag: forward or back 0.02 mm; sideways 50 mm, 36.5 mm |
| location of `Ctrl_Hips_Free`, `Ctrl_Spine`, `Ctrl_Spine1`, `Ctrl_Spine2`, `Ctrl_Neck`, `Ctrl_Head`, `Ctrl_Shoulder_Left/Right` | body offsets, shrug | set to zero by any touch: 30 to 50 mm (N1) |
| rotation of `Ctrl_Hips` | body turn | set to zero, moved into children (N2) |
| location of `Ctrl_Arm_FK_*`, `Ctrl_Toe_FK_*` | none (Copy Location wins; toe has no effect) | nothing |
| rotation of poles | none | reset, no effect |

## Starts the tester did not try (all in `out\starts_*.json`)

| start | touch mesh | hand drag: miss / feet | hips drag: miss / feet | cause |
|---|---|---|---|---|
| FK control moved 30 to 50 mm (8 controls) | 30.0 to 50.4 | miss up to 50.0 / 0.00 | 1.33 / 0.00 | N1 |
| `Ctrl_Hips` turned 30 deg, FK (X, Y, Z) | 0.004 (controls 30 deg, 67 mm) | 0.03 to 0.15 / 0.00 | 1.31 / 0.00 | N2 |
| `Ctrl_Hips` turned, IK (X 20, Z 30) | 0.004 to 0.008 (poles 147 to 293 mm) | 2.94 / 0.00 | 1.1 / 0.02 and 49.6 | N2; gap |
| both hips controls turned (Z 25 and X 15), FK / IK | 0.004 / 0.008 | 0.03 / 0.00 | 1.3 / 0.00; IK 43.1 | N2; gap |
| foot roll or `Ctrl_Foot_01` in IK | 0.000 | 0.03 / 0.00 | 0.02 to 54.8 | gap |
| switch 0.5 all limbs / arms only | 0.000 | 58.1 / 0.01 | 0.97 / 7.86; arms only 0.02 | N5 |
| switch 0.3 / 0.7 | 0.000 | 21.7 / 35.9 | 27.5 / 7.0 | N5 |
| arms FK + legs IK / arms IK + legs FK | 0.000 | 0.10 / 0.05 | 0.02 / 0.00 | none |
| FK knee bent 40 + twisted 40 | 0.000 | 0.03 | 3.19 (clamp 40.8 deg) | read clamp |
| FK knee back-bent 20 | 0.000 | 0.03 | 49.1 (clamp 14.5) | read clamp |
| FK elbow bent 60 + twisted 60 | 0.000 | miss 1.63 | 0.00 | read clamp |
| FK elbow back-bent 25 | 0.000 | miss 10.1 | 0.00 | read clamp |
| IK leg pole behind / to the side | 0.000 | 0.03 | 0.03 / skeleton miss 78.6 (foot clamp 27.2) | puppet limit |
| IK arm pole in front (elbow forward, hand clamp 111 deg) | 0.000 | 0.18 | 0.02 | none in keep; 272.5 if flipped (N6) |
| Euler keyed past 180 deg | | | | N3: 0.5 to 2.0 m at other frames |

## Fairness of the comparison with Rigify

- Same code, same thresholds (2 deg clamp split, drags as fractions of height), same start generator. The generator builds starts only from what the map names, so "same in kind" holds by construction.
- Where Mixamo looks better than Rigify, it is mostly the test. Touch 0.025 against 89 mm: Rigify's unwritten body controls move joints in FK, Mixamo's unwritten controls act only in IK and were tried in FK. Both rigs have free location on FK controls and a turnable body control; neither was tried on either rig, so both touch numbers are too low by the same blind spot (N1, N2, N7).
- Where Mixamo looks worse, it is the rig meeting a kit rule. Hips drag 91 mm against 0.45: Rigify's IK stretches, so its foot never hangs off a target; Mixamo has no stretch and legs at 99.9 % reach at rest. The cause is the relative target write (N4), which would fail on any rig without stretch.
- Drift, magnet and quality rows test the solver on the map's skeleton. They match Rigify within a few mm (hand 91.8 against 97.7 at rest) because the two maps share the limit table, the solver rules and almost the same proportions. They say nothing about either rig.
- IK fit 1.00 against 28.29 mm: the rig (no stretch, deform bones copy one bone each), not the test.
- The keep row is reported differently: the tester adds an all-joints column that the Rigify report does not have, and reads the drag frame as damage. The pinned-limb columns are comparable (0.8 / 0.3 / 0.4 against 0.2 / 3.4 / 3.9).

## What this rig teaches about the format and the tool

What the map could not say on this rig:
- the real IK target and the chain between it and the animator's control (foot roll stack, ball pivot, the foot aiming at a child of the control);
- that FK controls carry location (offsets), and that the body control carries rotation the user owns;
- the double hips (body turn at the hips head, pelvis turn at the waist);
- the switch as a blend, not two states;
- how close a limb is to full reach at rest, and that there is no stretch to take up a gap;
- Euler rotation order and the need for continuous values;
- which unwritten controls act only in one mode.

What a rig description must carry so nobody writes this map by hand (most of it can be measured, as the earlier measurer did for joints):
- per control: free channels (rotation and location), rotation mode, which deform joint each channel moves and by how much, in which switch state;
- per IK chain: the constraint's real target and pole bones, the control above them and the bones in between, stretch, and the rest reach;
- the switch property, its FK and IK values and that it blends;
- the body control and the pivot of every root-like control;
- controls that only act in one mode;
- no joint limits unless the rig has them (the puppet's own limits should be a tool setting, not copied from another rig).

Kit defects against rig-specific ones:

| item | kit (any rig) | this rig |
|---|---|---|
| FK control locations dropped (N1) | yes | 8 controls exposed |
| body control turn dropped (N2) | yes | `Ctrl_Hips` |
| Euler flips (N3) | yes | all 22 FK controls Euler |
| relative IK target keeps a gap (N4) | yes (rule) | no stretch, legs at full reach at rest |
| in-between switch (N5), flip write (N6) | yes | rig has free knee and elbow twist |
| read clamp moves pinned feet (knee, combined starts) | yes, as on Rigify | rig controls have no limits |
| ankle limit blocks the crouch | the copied table | no rig limit |
| test blind spots (N7), generated keys after retime (N8) | yes | |
| foot roll cannot be described | format | yes |

## What an animator would notice

| what | number |
|---|---|
| a click (zero-length drag) on a pose where the pelvis, spine, neck, head or a shoulder control was moved snaps it back | 30 to 50 mm |
| a click after turning the body control `Ctrl_Hips`: the pose stays, but the turn jumps into `Ctrl_Hips_Free` and `Ctrl_Spine` and the arm poles jump | 30 deg; poles 147 to 293 mm |
| a hand drag on a shot where the body turns (keyed `Ctrl_Hips`) | legs 72 to 88 mm off at other frames |
| a hand drag on a shot with any Euler control keyed past 180 deg (a head look round, a turn) | that part spins between keys: 0.5 to 2.0 m |
| dragging the hips down when a foot is planted with its IK target out of reach, or with the hips raised or turned, or with a sideways foot roll | the foot slides by the gap: 9 to 91 mm (the rig does the same by hand) |
| a hand drag with the IK/FK slider between 0 and 1 | the hand stops short: 22 to 58 mm |
| switching a limb to IK or FK through the tool on a twisted or back-bent limb | 95 to 273 mm |
| dragging the hips with a foot pitched 30 deg | the hips do not go down: 49 mm short |
| a click on poses made only with rotations and IK moves | nothing changes (0.000 to 0.025 mm) |
| dragging a hand holds the feet | 0.00 to 0.20 mm |
| many drags back and forth without the magnet | hand 82 to 395 mm away (puppet), as on Rigify |

## Not checked

- Windowed runs, undo, the operator in a window, GPU, timings.
- The v2 rows I did not rerun myself: round trip, v2 touch, quality, writer, heavy meshes (reproduced only as part of the kit rerun where listed above; quality, writer, round trip and heavy not rerun at all).
- Which puppet limit stops the hips in the kit's `combined_ik_1` start (only that opening all limits removes it, and the ankle box alone does not).
- Whether Rigify's FK control locations and `torso` rotation are dropped in the same way (the code path is the same and the channels are free; not run on Rigify).
- Foot roll combined with a target out of reach, poles keyed through flips, NLA, non-Bezier keys, other subjects.
- A fix for any defect beyond the diagnosis patches named above. The absolute target write is shown only for the case without foot roll.

## Files

All under `<work>\engines\mixamo\review\`.

- `REVIEW.md` (this file).
- `frozen\` byte copy of the kit (20 of 20 OK); `patched\` the same with three `REVIEW` lines, enabled only by `RV_FIX_LOC` and `RV_FIX_TR` (`PATCH_NOTE.txt`).
- `rig\` the rig copy, the tester's map copy, `map_widefoot.json`, `map_wideall.json`.
- `scripts\`: `run.sh`, `run_kit_test.sh`, `rv.py` (helpers), `audit.py` (map and controls), `starts.py` (touch, hand and hips drags, rig-alone move from 62 starts), `gapfix.py` and `armgap.py` (IK gap cause and the absolute target), `diag2.py` (knee and foot read error), `diag3.py` (the kit's own combined and keyed starts, run in memory), `keep_euler.py` (keep, body turn, Euler), `memflip.py` (memory in IK and FK, write-mode flips), `repro.py` and `repro_hold.py` (drift, magnet, fit, hold), `rigify_locks.py` (read-only lock check of the reference rig).
- `out\`: one log and json per script (`*.env` records code and map variant per run); `out\kit\` the kit rerun on my copy (touch, pinned, memory, keep, drift, magnet, rigdrift, fit, hold); `out\kit_widefoot\` the kit's pinned test on quick starts with the wide-foot map.
