# Puppet mode on real rigs: findings of the test round (#7175)

8 December 2026. Record for PR #7256. Subject: the light biped of the controlled test file, rigged by Rigify, Auto-Rig Pro, CloudRig, Rig Creator and the Mixamo add-on's control rig. This document states what was measured and what the reviews corrected. It makes no recommendations. Where a number is the reviewer's, it says so. Every figure has a place in `SOURCES.md`.

## 1. Terms

Defined here, used below.

| Term | Meaning |
|---|---|
| Puppet | A plain skeleton of main joints (27 on the Rigify, Mixamo and Rig Creator maps, 26 on the Auto-Rig Pro and CloudRig maps, whose spines have two bones) that lives in memory, not in the user's armature. A solver poses it while the user drags. |
| Map | One JSON file per rig. It is the only place the test code learns about a rig: which bone gives each puppet joint, which control turns it, the IK/FK switch, IK targets and poles, the body control, pins, limits. |
| Kit | The test code and tools: the puppet, the writer, the solver, the map check and the rig-level tests. Three versions were built. |
| Joint, joint kind | A puppet joint is a named point with a parent. Kinds: ball (three rotations), hinge (one rotation), fixed (follows the parent), tip (an end point). |
| Control | A bone the animator moves: FK bone, IK target, pole target, body handle. |
| Deform bone | A bone that moves the mesh. |
| Read bone | The bone a puppet joint takes its position and rotation from. The kit's map names a deform bone. The reviews showed that a non-deform bone (a result bone, an ORG bone, a control pivot) can be a better read bone on some rigs. |
| Press | The mouse press that starts a drag. |
| Press pose | The pose the rig has at the press. Since version 2 the solver pulls toward it and pinned parts hold their press orientation. Version 1 pulled toward the rest pose. |
| Write, fit | The tool turns and moves the rig's controls so the rig's deform bones match the solved puppet, runs dependency updates until nothing moves more than 0.01 mm, then keys plain keys. |
| Absolute write | Every control is rebuilt from the puppet's pose alone. What the puppet cannot hold (a wrist bend, a twist, a moved control) is lost. |
| Relative write | A control keeps the value it had at the press and only the change the drag makes is composed onto it. Added by fix F1. |
| Touch test | A press with no movement (a zero-length drag) on every joint. Nothing should change. The result is the largest move of the rig's deform bones or of the evaluated mesh. |
| Start | The pose a test begins from. A start made by the solver is not a user-made pose. A user-made pose is made with the rig's own controls. |
| Pin | A part (a foot) that the solver holds in place during a drag. A pin holds position and, for feet, orientation. |
| Pinned foot moved | Largest move of the foot or toe on the rig during a drag of a hand or the hips. |
| Target miss | Distance between the dragged joint and the cursor target at the end of a drag. |
| IK target gap | Distance between the place an IK control asks for and the place the rig's limb end really is. It is not zero when the target is beyond the leg's reach and the rig does not stretch. |
| Write mode | Setting of the tool for IK/FK: `keep` (flip no limb), `fk`, `ik` (flip every limb to that mode and key the switch). |
| Remembered pose | The puppet pose kept between drags. It is used only if a state key (written channels, switches, frame and, since F2, the rig's joints and the object transform) still matches. Otherwise the pose is read from the rig again. |
| Return magnet | An option. It stores the poses a joint was dragged through and snaps a return near a stored place to the stored pose. |
| Drift | Largest joint distance from the start pose after N out-and-back drag cycles. |
| Fit shift | Distance and angle, per puppet joint, between the solved puppet and the rig's deform bone after the fit. |
| Skinned mesh error | The mesh skinned on the puppet's joints with its own weights, against the mesh the rig makes. |
| Lag | During a drag that writes the rig on every move, the mesh after one update against the same move fully settled. |
| Write every move, write on release | Variant (a) writes the rig on every mouse move and shows the rig's mesh. Variant (b) draws the skeleton as lines and writes the rig once on release. |
| Gain | Factor on a control's written angle, in the map. |
| IK stretch | A rig setting that lets an IK chain change length. |
| Twist, swing | Rotation about the bone's own axis, and rotation of the bone's direction. |
| Clamp | The puppet's joint limits change the pose it reads from the rig. `limit_clamp_deg` is the size. |
| Within limits, beyond limits | Starts split by whether the clamp is under or over 2 degrees. |
| Check | The kit's map check: bones exist, rest pose matches, each control alone, hinge axis against the control's axis, switch values. |
| mm | Millimetres on the rig's deform bones or the evaluated mesh. Character height is 1788 mm (Mixamo 1854 mm). "H" is that height: 0.08 H is 8 % of it. |

## 2. Short answer

- **Core idea holds where the map is right.** With FK limbs the rig's joints match the solved puppet to 0.00 mm (Rigify), 0.004 mm (Mixamo), 0.003 mm (Auto-Rig Pro). Plain keys round-trip exactly (0.0000 mm on Rigify, also after reload). IK keys hold a pinned foot to 0.01 to 0.16 mm on the four rigs whose map has IK (the Rig Creator map has none). FK keys slip 19 to 20 mm.
- **A map is hand work and it fails quietly.** Effort was 10 minutes (Mixamo) to about 40 minutes (CloudRig, Rig Creator). The testers worked from the measuring round's reviewed truth tables and the earlier reviews; the Rig Creator tester states that without them each control would have had to be measured. These times are not the effort for an unknown rig. In three of four engine runs the tester's map choice was part of the failure (Auto-Rig Pro upper arm and thigh bones, CloudRig spine gains, Rig Creator `spine1`). Mixamo's map was right as far as the format goes; its failures were kit failures or the rig meeting a kit rule (the IK target gap, 5.5), and its joint limits, copied from the Rigify table as in every map, stopped a hips drag (5.8).
- **Three tool defects show on every engine where they were looked for.** Location channels of FK controls are zeroed on write (Mixamo, Auto-Rig Pro, Rig Creator: 30 to 54 mm on a touch). The body control's own rotation is reset on write (Mixamo, Auto-Rig Pro, CloudRig, Rig Creator: poles jump up to 321 mm). Euler and quaternion values are written without continuity, so keys past 180 degrees make the part spin between keys (401 to 2109 mm). Rigify was not run against any of the three. The Mixamo review judged the version 3 kit, as frozen, not fit for animator use on that rig.
- **Touch tests were too kind.** The starts never moved a control's location, never turned the body control, and never used scale, in-between switch values or keys past 180 degrees. Clean touch results on Mixamo (0.025 mm), Auto-Rig Pro (0.0045 mm) and Rig Creator (0.0051 mm) hold only for the starts the kit built.
- **Pins fail where an IK target is out of reach on a rig that cannot stretch.** A hips drag then moves the pinned foot by the IK target gap, up to 88 to 91 mm. The rig does the same with no tool (89.4 mm on Auto-Rig Pro and CloudRig, 92.7 mm on Mixamo). With IK stretch switched on the effect vanished on Auto-Rig Pro and CloudRig. Rigify did not show it on its starts; the reviews attribute that to its IK stretch (not tested with stretch off).
- **Repeated-drag drift is not solved.** Without the return magnet the puppet's hand (the puppet alone, on each map's skeleton) ends 64 to 453 mm away after 200 out-and-back cycles, depending on map and start. The magnet returns stored poses bit for bit (a cache). An off-path return 30 mm beside the stored place drifts 93 to 103 mm.
- **Limits copied from the Rigify table are guesses.** They stop hips drags from poses with a foot pitched or rolled about 30 degrees (43 to 89 mm short on Mixamo, Auto-Rig Pro and Rig Creator).
- **The read bone matters.** Twist-split rigs hide the twist on the bone the map names. Auto-Rig Pro with result bones: angle error 22.37 to 0.035 degrees. CloudRig with ORG bones: read error 0.002 mm. The kit's check refuses non-deform joint bones, so these maps cannot be checked.
- **Two tester conclusions about spines were wrong.** CloudRig's spine is not unfit for the format: a gain other than 1 hit a kit defect, and a better map inside the format gives a 0.25 mm hand miss and 0.00 touch on the spine starts. Rig Creator's `spine1` has a control (`rot_spine_DOWN.001`); with one more map line the check passes and the FK fit goes from 32.7 to 0.015 mm.
- **Rig Creator's IK state is reachable but not portable.** The switch is an object property group of the add-on. A wrapper outside the format drives it as well as Rigify (touch 0.007 mm, feet 0.45 mm). A shot keyed in one state is 152 to 1108 mm off when opened in the other.
- **Speed.** One mouse move costs 17 ms (light mesh), 55 ms (170k vertices) and 132 ms (680k) when the rig is written every move, single-threaded. Drawing only the skeleton costs 14 to 21 ms at any size. These are draw-callback times; a synchronous buffer swap adds 3 to 9 ms (version 2 review). The 962-bone Rig Creator rig costs 5.5 times Rigify per dependency update.
- **Format limits confirmed by the data.** The map cannot say: shared controls with fractions, double controls, control sets that change with a switch, body-control rotation, IK goals clamped by a Limit Distance, foot roll stacks, scale, location, in-between switch values, a switch that is not a bone property.

## 3. What was tested and how

### 3.1 Build and runs

Bforartists 5.3.0 on the Blender 5.4.0 Alpha core, Windows. All engine runs were headless: `-b --factory-startup -t 1`, fresh user resources, no autoexec, add-ons not loaded unless a run says so. Rig files were opened read only and never saved. Windowed runs (own process, simulated events, Vulkan, NVIDIA GeForce RTX 4090) exist in version 1 (one run set by the tester, seven runs by the reviewer) and version 2 (two by the tester, one by the reviewer). Version 3 and the four engine runs were headless only.

### 3.2 The three kit versions

| Version | What it is | What the review of it found |
|---|---|---|
| 1 | Hand-written Rigify map, the 7175 solver, a new writer for IK targets, poles, switches and keys, a modal operator in a window. | Asked for fixes R1 to R7 (press-pose prior and orientation, constrained controls in the writer, IK stretch, skinned mesh, correct window clock, undo steps). Overturned several conclusions (section 10). |
| 2 | R1 to R7 in. Skeleton built from the map, no bone or joint names in the code. Solver presets with default `press_e` (rules for redundant joints), return magnet as an option, remembered pose with a state key, write modes, operator as a workspace tool, corrected clock, skinned mesh comparison. | Found the tool unsafe on user-made poses (nine defects; those that carry into this record are in sections 5.14 and 10). Two fixes applied to a copy: F1 relative write, F2 state key also covers the rig's own joints and the object transform. |
| 3 | Version 2 with F1 and F2, C3 (an explicit hinge axis is made unit length), a check that reports each hinge axis against the axis the rig's control turns, a `map_fix` tool, rig-level tests driven only by the map (touch, pinned, memory, keep, stretch, drift, magnet, rig drift) over 171 starts made with the rig's own controls, a runner, a map guide that lists what the format cannot express. | Not reviewed as a whole. Each engine run was reviewed on its own. |

### 3.3 Who did what, per rig

| Rig | Tester | Reviewer |
|---|---|---|
| Rigify | Version 1 and 2 testers, then the version 3 reference run by the kit's author. | Review of version 1 and review of version 2 (own scripts). No review of the version 3 run: the version 3 report reruns the version 2 reviewer's scripts on version 3 code, but that rerun was made by the kit's author. The version 3 reference table was not independently reviewed. |
| Mixamo add-on's control rig | Engine tester, first map, 0 corrections. | Independent review, own scripts, kit rerun. |
| Auto-Rig Pro | Engine tester, 2 map corrections. | Independent review, whole kit rerun (22 result files identical), own scripts. |
| CloudRig | Engine tester, 3 map corrections. | Independent review, 12 map variants. |
| Rig Creator | Engine tester, 2 map corrections, add-on off and on. | Independent review, 3 maps, add-on state through a wrapper. |

Rule used when tester and reviewer differ: the reviewer's number and cause win. Section 10 lists what that overturned. All four engine reviewers reproduced the testers' headline numbers (to the digit in most rows). The differences are in the reading, the cause and the starts.

### 3.4 What the tests are

| Test | What it measures |
|---|---|
| Fit | Joint and angle distance between the rig and the solved puppet after writing and settling, over 15 drags (reach, crouch, step, twist, knee at 3 sizes). Also skinned mesh error and lag. |
| Round trip | Key frame 10, go to frame 1 and back, save and reload. Rig against fitted rig. |
| Foot hold over time | Feet pinned at the same place in two keyed poses while the hips move 287 mm. Slip of foot and toe in between, for IK keys, FK keys, generated keys, and after retiming. |
| Touch (rig level) | A press with no movement on every draggable joint, from starts made with the rig's controls. Measured on the rig and the mesh, not on the puppet. |
| Pinned | A real hand drag (0.06 of height) and a hips drag (0.05) with feet pinned. Pinned foot moved, target miss. |
| Memory | An edit the tool cannot see, then a touch. Is the remembered pose used, and what does the rig do. |
| Keep | A hand drag at frame 11 between keys at 1 and 21 made with the rig's controls. What changes at other frames. |
| Stretch | What switching IK stretch off does to an existing IK animation. |
| Drift, magnet, rig drift | 200 out-and-back drag cycles on the puppet, with and without the magnet, and through the rig. |
| Quality | Drag miss, pin error, free joints moved, iterations, ms. |
| Writer | Controls with no parent that follow another bone (Child Of, Armature). |
| Heavy | One write and one dependency update on baked meshes of 170k and 680k vertices. |

## 4. Results per rig

Reviewer-corrected for the four engine columns. The Rigify column is the kit author's own version 3 reference run, which no review checked (its version 2 rows were reviewed). Where a CloudRig or Rig Creator cell gives one value, it is the tester's map. All columns use the frozen version 3 kit. The kit's start sets are built from each map and differ: Rig Creator has no IK starts (78 against 144 to 171), and the unwritten-control group probed torso controls on Rigify but harmless world controls on Auto-Rig Pro (section 6). "Tester map" is the engine tester's map. "Best map" is the reviewer's best map for that rig, found inside the format: for CloudRig the map the review calls LIKO (the spine written through one control at gain 1, the IK spine through the limb's IK target slot, limb joints read from the ORG bones; see 7.3), for Rig Creator the tester's map with `spine1` written, for Auto-Rig Pro (fit rows only) the variant with result bones as joint bones. Rigify uses the version 3 map and the column is the kit author's own reference run.

| Row | Rigify (v3 map) | Mixamo control rig (tester map) | Auto-Rig Pro (tester map; result-bone variant where marked) | CloudRig (tester map / best map) | Rig Creator (tester map / best map) |
|---|---|---|---|---|---|
| Map effort | 4 problems at the first check, 4 corrections (hands fixed to ball, 2 knee axes). Time not stated | About 10 minutes, 0 problems, 0 corrections | 15 to 20 minutes plus 1 minute, 2 corrections (knee axes 5.7 deg), 0 problems at the end | About 40 minutes, 3 corrections (2 knees, toe_R), 6 problems left on the tester's map. Best map built by the reviewer from variants | About 40 minutes, 2 corrections (both elbows, 11.0 deg), 2 problems left. Best map = tester's map plus one line, check 0 problems |
| FK fit, joint max over 15 drags | 0.00 mm (angle 17.2 deg is twist only, v2) | 0.004 mm, 0.02 deg | 0.003 mm, 22.4 deg twist only. Result bones: 0.035 deg | Tester map: 139.23 mm, 53.55 deg (kit, 15 drags). Best map: 10.23 mm at reach 1.0 and 4.71 mm at twist 0.5 in the review's own drags (twist 1.0 not run, so not a maximum over the same 15 drags); 0.00 mm with joints on the control pivots, a map the check refuses | 32.7 mm, 16.7 deg / 0.015 mm, 12.2 deg (spine1 twist only) |
| Skinned mesh, puppet vs rig, max | 18.12 mm | 0.006 mm | 22.6 mm | 154.34 mm / not stated | 49.5 mm (p95 35.6) / 36.5 mm (p95 8.6; the rest is the eyes) |
| IK fit as found (the tool's number) | 28.29 mm (IK stretch on); 0.52 mm with stretch off | 1.00 mm (no stretch; the reach pose does not settle) | 0.56 mm (no stretch as found) | Tester map, kit (the map forces the spine to FK): 139.23 mm, 100.20 at reach 0.5. Best map, the review's own drags, arms in IK and the spine in its stored IK state: 2.16 mm at reach 0.5, 3.48 at reach 1.0 | Not expressible in the format. With a wrapper and an IK map: 30.28 mm (13.61 mm with stretch off) |
| Touch, kit starts, worst mesh | 89.19 mm (171 starts; unlisted body controls and a spine turned past the limit) | 0.025 mm (159 starts) | 0.0045 mm (148 starts) | 112.25 mm (144 starts) / 0.23 mm (151 starts) | 0.0051 mm (78 starts) / 0.0057 mm (81 starts) |
| Touch, reviewer's wider starts | Not run. The version 2 review's 18 user-made starts: 0.00 mm after F1 and F2 | FK control moved 30 to 50 mm: 30.0 to 50.4 mm. `Ctrl_Hips` turned 30 deg: mesh 0.004 mm, but the turn is reset and poles jump 147 to 293 mm | A written FK control moved 54 mm: 53.6 mm (2 of 46 starts). Body control yawed 35 deg: mesh 0.002 mm, poles 321 mm | Body control turned 30 or 90 deg: tester map 143.66 or 540.85 mm, best map 65.43 or 182.31 mm. Spine starts 0.00 mm on the best map | FK control moved 30 mm: 30.8 to 33.3 mm. Body control turned 30 to 45 deg: 25.6 to 96.1 mm / mesh 0.004 mm, but `Root_hip` moves 129 to 191 mm |
| Pinned feet, hand drag / hips drag, within limits | 0.01 / 0.45 mm | 0.04 / 91.28 mm | 0.043 / 87.99 mm | 0.05 / 87.99 mm (all maps) | 0.004 / 0.006 mm (FK). IK state through a wrapper: 0.010 / 0.448 mm |
| Target miss, hand drag median / max; hips drag median / max | Hand 0.13 / 0.14 (beyond limits 11.0); hips 1.33 / 88.8 | Hand 0.03 / 15.2 within limits, 20.1 beyond; hips 1.33 / 49.4 within, 85.7 beyond | Hand 0.03 / 14.84; hips 1.33 / 88.85 | Hand 18.31 / 108.61, best map 0.25 / 19.82; hips 1.33 / 66.30 | Hand 3.00 / 17.7, best map 0.033 / 15.3; hips 1.33 / 86.8 |
| Cause of the large hips-drag foot move or miss | Not isolated, not reviewed (88.8 mm, one start, foot control turned 30 deg about its long axis). The kit author names the foot orientation pin; 5.8 lists the same start under copied limits, and a similar start on Auto-Rig Pro was traced to the copied foot box limit | IK target gap (9 to 147 mm) | IK target gap (9 to 143 mm) | IK goal beyond the Limit Distance (70 to 142 mm) | Straight-knee lock (86.8 mm); foot pitched 33 deg (56.8 mm) |
| Stretch off against an existing IK animation | 96.8 to 150.3 mm, 30 of 30 frames (reviewer's animation: 115.9 mm) | 0.0 mm (no stretch) | 0.0 mm (working IK is the no-stretch twin) | 0.00 mm (stretch off as stored) | Not run (no IK in the tester map) |
| Drift, puppet, 200 cycles, rest start, hand / hips / foot / chest | 97.7 / 29.8 / 128.6 / 32.8 | 91.8 / 30.2 / 128.4 / 33.5 | 135.3 / 29.8 / 128.6 / 32.8 | 125.8 / 29.8 / 128.6 / 32.8 | 92.0 / 29.9 / 128.6 / 32.9 |
| Drift through the rig, crouch start, re-read every press, hand / foot | 94.5 / 60.0 | 81.7 / 17.0 | 91.5 / 52.1 | 1393 / 355 (best map 220.9 / 16.1) | 52.7 / 16.1 |
| Lag during a drag, FK, mesh max | 29.46 mm | 25.6 mm | 18.3 mm | 47.03 mm | 9.6 mm |
| Foot hold: IK / FK / FK plus generated keys after retiming | 0.15 / 18.99 / 103.2 mm | 0.049 / 20.4 / 107.05 mm | 0.057 / 19.0 / 103.2 mm | 0.01 / 19.04 / 103.24 mm | FK 18.99 / generated keys after retiming 103.2 mm (IK rows equal FK, no IK in the map) |
| What the map could not say | Spine and thigh deform twist; body controls it does not list (hips, chest, tweak controls) | Double hips control (`Ctrl_Hips` turns the body, `Ctrl_Hips_Free` turns pelvis and legs), foot roll stack, free location of 8 FK controls, in-between switch; the rig has no joint limits | Second thigh control, twist and stretch controls, joint bone with no twist (upper arm, thigh), length controls, free location, body rotation, in-between switch | Shared spine controls with fractions of 0.5, controls that change with a switch (FK-Spine and FK-Chest, or CHST-Spine), read bone on the ORG layer, body rotation, IK goal clamped by a Limit Distance | The switch (object property group), spine1 twist that follows the pelvis, free location, body rotation, scale, 30 tweak controls, eyes aiming at a target, two IK constraints and a foot roll stack |

Notes on the table.

- The puppet-only drift row is the solver on the map's skeleton. Hips and chest agree across rigs within 1 mm, and the foot within 1 mm except Auto-Rig Pro (crouch 24.8 against 16.1, reach and crouch 32.5 against 18.8). The hand does not agree: 91.8 to 135.3 mm at rest, 307 to 453 mm from the reach and crouch start. The reviews attribute the agreement to the shared limit table, rules and near-equal proportions, and the hand difference to the different arms. It says nothing about the rig. The rig-drift row is where the rig adds error. CloudRig's 1393 mm is the gain defect (5.6) fed back 400 times.
- Rigify's 0.45 mm hips-drag foot move holds because its IK stretches. Section 5.5 gives the table for the others.
- Mixamo's 91.28 mm start is an IK foot target pulled down 148 mm.
- The foot-hold FK column is FK keys only. Generated keys hold (0.004 to 0.20 mm) but break when key B is retimed (103 to 107 mm).
- CloudRig's best map used the limb `ik.target` slot to carry the IK spine. That stretches what an IK target means. It is a workaround, not a format feature.

## 5. Defects of the tool found by the reviews

Each defect lists the rigs it was measured on, the size, the cause and whether a fix was tested. "Diagnosis patch" means a change made only to isolate the cause on a copy of the kit.

### 5.1 Location channels of FK controls are zeroed on write

| Rig | Size |
|---|---|
| Mixamo | Touch 50.0 mm (pelvis, spine), 30.0 mm (chest), 40.0 mm (neck, head, shoulders), from a 30 to 50 mm move. Eight written controls have free location. Hand drag misses by the same 30 to 50 mm. Keyed: whole body 201 mm at the drag frame against 157 |
| Auto-Rig Pro | Control moved 54 mm (`c_root.x`, both spine controls, neck, head, shoulder): touch 53.6 mm, hand drag miss 53.6 mm |
| Rig Creator | Four controls carry a working location (shoulders, neck, head): touch 30.8 to 33.3 mm, hand miss about 30 mm after a shrug, a keyed shrug is keyed 0 at the drag frame |
| CloudRig | Not measured as its own row |
| Rigify | Not run. The mapped FK controls have unlocked location (all but hands and feet, read from the lock flags); whether that location moves a joint was not checked. The code path is the same |

Cause: the writer sets the location of a control it writes by rotation to zero. Only IK targets, poles and the body control get a translation. Fix: a diagnosis patch on Mixamo that keeps the press location gave touch 0.000 mm and hand miss 0.03 to 1.48 mm. No fix was built to ship.

### 5.2 Body control rotation is reset on write

| Rig | Size |
|---|---|
| Mixamo | `Ctrl_Hips` turned 30 deg: mesh 0.004 mm, but the control's 30 deg is reset and moved into `Ctrl_Hips_Free` and `Ctrl_Spine`. Location changes up to 67 mm, arm poles 147 to 293 mm. Keyed body turn: legs 71.5 / 87.8 mm at frames 5 / 16 (FK) |
| Auto-Rig Pro | Yaw 35 deg: three controls change by 35 deg, IK arm poles move 321 mm, mesh 0.002 mm at the frame |
| CloudRig | TORSO-Spine turned 30 / 90 deg: 65 / 182 mm on the best map, 144 / 541 mm on the tester's map |
| Rig Creator | Tester's map: touch 25.6 to 96.1 mm, hand miss 63 to 93 mm. With `spine1` mapped: mesh 0.004 mm, but the turn jumps into the spine controls and `Root_hip` moves 129 to 191 mm. Keyed body turn 0 to 60 deg: legs 114.5 mm at other frames |
| Rigify | Code reading only. Torso rotation is free; not run |

Cause: the body control (the "translate" control) is written with its base rotation. Fix tested as a diagnosis patch on Mixamo only: keeping the press orientation gives touch 0.000 mm and legs 0.42 / 0.59 mm at other frames.

### 5.3 Euler and quaternion continuity

| Rig | Size |
|---|---|
| Mixamo | All 22 FK controls are Euler. Head Z keyed 170 to 200: the key at 11 becomes -175, head 506 / 578 mm at frames 5 / 16. `Ctrl_Hips_Free` Z 0 to 400: 1609 / 2023 mm |
| Auto-Rig Pro | Body yaw 150 to 230 deg: largest step per frame 6.0 deg / 94 mm becomes 59.2 deg / 890 mm. A small turn: 3.7 to 4.8 deg, 59 to 74 mm |
| CloudRig | FK-Hand.R X keyed 170 to 230: value 200 rewritten as -160, mesh up to 401 mm between keys |
| Rig Creator | Quaternion form: a key past 180 deg from rest gets the opposite sign. Upper arm keyed 160 to 240 deg: 1409 to 1442 mm at other frames, 172 deg of spin. Body spin 0 to 400 deg: legs 1853 mm, whole mesh 2109 mm. The control need not be dragged: every control is rewritten |
| Rigify | Not checked. Two Euler controls (head XYZ, shoulders YXZ) |

Cause: Euler values are written with `to_euler` without the previous value. Quaternions are written with `to_quaternion` (w not negative) without making the sign compatible. No fix was tested. The testers' own checks keyed puppet-made poses and could not see it (Auto-Rig Pro "no curve over 150 deg" is for puppet poses).

### 5.4 A blended IK/FK switch is rounded to one side

| Rig | Size |
|---|---|
| Mixamo | Switch 0.5: hand drag misses 58.1 mm, hips drag moves a foot 7.9 mm. 0.3: 21.7 / 27.5 mm. 0.7: 35.9 / 7.0 mm. Touch 0.000 mm |
| Auto-Rig Pro | Switch 0.5: hand misses 76 to 80 mm. Legs at 0.3: pinned feet 26.7 mm (0.3 times the hips move). Switch 0.5 with FK and IK posed differently: feet 10.28 mm |
| CloudRig, Rig Creator, Rigify | Not tested (Rig Creator's switch is a float; mixed values not checked) |

Cause: the tool finds the nearest mode and writes only that chain. The switch is a float on these rigs. No fix was tested.

### 5.5 IK target gap and the pin rule

The relative write keeps an IK target where it was. If the target was out of reach, the foot hangs short of it. A pin holds the puppet's foot, not the rig's. When the hips go down the leg can reach further and the foot drops toward its target. The foot moves by the gap or by the hips move, whichever is smaller.

Hips drag (0.05 of height: 93 mm on Mixamo, 89 mm on the others), IK foot target pulled down, no stretch:

| Rig | Target pulled down | Gap | Pinned foot moved by the tool | Rig alone, body control lowered by the same amount, no tool |
|---|---|---|---|---|
| Mixamo | 148 mm | 147.3 mm | 91.28 mm | 92.7 mm |
| Mixamo | 37 mm | 36.1 mm | 36.12 mm | 36.1 mm |
| Auto-Rig Pro | 143 mm (0.08 H) | 142.1 mm (the rest leg is 1 mm short of full reach) | 88.0 mm | 89.39 mm |
| Auto-Rig Pro | 72 mm | 70.5 mm | 70.5 mm | 70.55 mm |
| Auto-Rig Pro | 9 mm | 8.0 mm | 8.0 mm | 7.99 mm |
| CloudRig | 0.08 H | 142.0 mm | 88.0 mm | 89.4 mm |
| CloudRig | 0.04 H | 70.5 mm | 70.5 mm | 70.5 mm |
| CloudRig, 20 deg pelvis tilt, targets untouched | none | 16.5 mm | 16.55 mm | 16.5 mm |
| Rig Creator, IK state | 143 mm | not measured | 0.45 mm. The hips stop 88.9 mm short instead; the review attributes that by analogy to the straight-knee lock (5.9), not isolated, and finds no gap problem on this rig because its leg IK stretches | not run |
| Rigify | not seen on its starts | not applicable (IK stretch on as found) | hips drag within limits max 0.45 mm | not run |

With IK stretch on the effect vanishes (Auto-Rig Pro `auto_stretch` 1: 0.00 mm; CloudRig `ik_stretch_*` 1: 0.004 mm).

Fixes tested as diagnosis, not safe. Snapping the target onto the foot before the drag holds the ankle to 0.01 to 0.02 mm but changes the user's pose at the press. On Auto-Rig Pro that is up to 90 mm of mesh at a 143 mm gap. On Mixamo a position-only snap turns the foot 3 to 32 deg. Only a full placement (position and orientation) holds both, and with foot roll in use it is worse than the frozen write (45.54 mm and 56.84 mm). An IK hand pushed out 0.08 H shows the same rule on the arm (Auto-Rig Pro: the rig's hand misses 14.5 mm, the puppet's 0.03 mm; Mixamo: 15.2 mm, absolute target write 0.03 mm).

### 5.6 A gain other than 1

Measured on CloudRig only (spine controls with gain 2.0). The kit predicts a gained control at its unscaled angle, so its children are written against a parent turned by 1/gain of its real angle. A gain other than 1 also forces the absolute write.

| Map | FK fit reach 0.5 | Touch worst on spine starts | Hand drag from rest |
|---|---|---|---|
| Tester's map (gain 2) | 100.20 mm | 102.99 mm | 20.61 mm |
| Same map, one-line diagnosis patch | 6.33 mm | 353.29 mm (IK spine starts) | 0.25 mm; but 152.73 mm in the stored IK spine state |
| Gain 1 on the same controls | 42.34 mm | not stated | not stated |
| Best map (gain 1 on one control, no code change) | 6.33 mm (0.00 mm on control pivots) | 0.00 mm on 22 spine starts | 0.25 mm |

The one-line patch is not a fix. It breaks the case where the gained control is overridden by a constraint (152 to 353 mm).

### 5.7 Fixed segment lengths and ignored scale

The puppet uses the rest lengths. The rig's length and scale controls are not seen.

| Rig | Size |
|---|---|
| Rig Creator | Leg segment scaled 1.15: pinned feet move 13.2 to 26.2 mm. Body scaled 1.1: 8.8 mm. Hand misses 9.5 to 12.0 mm. Shin stretch tweak moved: 36.9 mm. Hip tweak moved: 32.1 mm. 19 written controls have scale that moves joints |
| Auto-Rig Pro | `stretch_length` 1.3: feet 26.6 mm, hand miss 16.8 mm. `c_stretch_leg` moved 54 mm: feet 32.5 mm. `c_root.x` scaled 1.2: feet 17.6 mm |
| Others | Not tested |

No fix was tested. Scale is kept on the control but not modelled.

### 5.8 Limits copied from another rig

The ankle box (0.8 rad), the ankle rule (plus or minus 50 deg) and the other boxes come from the Rigify table. The Mixamo rig has no limits on its FK controls (checked by posing). Auto-Rig Pro locks two axes of its elbow and knee controls. Rigify's FK controls have no rotation locks (lock flags read). Limit constraints on the other rigs were not read.

| Rig | Size |
|---|---|
| Rigify | The crouch at size 1.0 reaches 42.9 deg of dorsiflexion (review). A limit of 40 deg leaves the hips 7.6 mm short. One start in the v3 pinned test (foot control turned 30 deg about its long axis) leaves the hips 88.8 mm short (cause not isolated; the kit author names the foot orientation pin, see 7.1) |
| Mixamo | Foot control pitched 30 deg: hips miss 49.4 mm. With the foot box at 1.6 rad: 1.33 mm |
| Auto-Rig Pro | A 30 deg pitched or rolled foot stops a hips drag at 43 or 89 mm. Foot box at 1.5 rad: 1.33 mm |
| Rig Creator | Foot tweak pitched 32.6 deg: hips stop 56.8 mm short. Ankle rule widened to plus or minus 89: 1.33 mm |
| CloudRig | Spine and clavicle boxes (0.45 and 0.4 rad) clamp 30 deg user poses. Kit pinned rows up to 11.8 mm |

Fixes tested: widening the limit, as a diagnosis. The within/beyond-limits split cannot see a start that sits near a limit.

### 5.9 Read clamp and the straight-knee lock

A knee or elbow bent backwards, or turned off its hinge, is clamped when read. The relative write then composes the solver's change onto a leg in a different configuration.

| Rig | Size |
|---|---|
| Mixamo | Knee control turned 30 deg on X or Z: pinned foot 82.6 and 23.9 mm. Knee back-bent 20 deg: 49.1 mm (clamp 14.5 deg) |
| Auto-Rig Pro | Knee bent backwards 15 deg: pinned feet 31.64 mm (clamp 9.5 deg) |
| Rig Creator | Straight-knee lock: a knee read beyond its range is clamped to exactly straight, and the solver does not bend a straight leg. Hips drag misses 86.8 and 72.5 mm (the tester blamed the toe clamp). Both knees turned back -10 deg: 89.1 mm. -5 deg: 1.47 mm. Opening the knee range to -30 deg: 62.2 and 43.1 mm. Not solved |
| Rigify | Clamp from a spine turned 30 deg: 8.83 mm |

### 5.10 Joints read from deform bones

| Rig | Size |
|---|---|
| Rigify | Every FK angle error is twist about the bone with swing 0.00 deg (spine1 6.90 deg in v1, up to 17.2 deg at uarm_L in v2). Skinned mesh up to 10.3 mm (v1 review), 14.8 mm (v2), 27.0 mm on the v2 reviewer's own drag |
| Auto-Rig Pro | The upper arm bone `c_arm_twist_offset` and the thigh bone `thigh_twist` carry 0.0 deg of a 30 deg twist. All of it is in the next bone. The elbow or knee is read 7 to 30 deg off its hinge. Result bones (`arm.l`, `thigh.l`): FK angle error 22.37 to 0.035 deg, IK to 0.14 deg. Starts beyond limits 76 to 34. Starts where the old write loses over 1 mm 90 to 37 |
| CloudRig | The write is right (the control gets the full 30 deg). The read takes 3.0 of 30 deg from `DEF-UpperArm_1`: puppet hand 137 mm and toe tip 245 mm from the rig. Read from the ORG bones: read error 0.002 mm, misses 0.12 and 0.15 mm |
| Rig Creator | Spine1 twist (12.2 deg) comes from `cont_spine.002`, a child of the pelvis control. Eye bones aim at a target and make up to 36.5 mm of the mesh error on the best map |

The kit's check refuses a joint bone that is not a deform bone ("not a deform bone"), although the code works with one. The maps that fix the read cannot be checked.

### 5.11 Limbs whose mode the tool flips still use the absolute write

Applies to write modes `fk` and `ik`.

| Rig | Size |
|---|---|
| Rigify | Zero-length drag with write mode `ik` from a user FK start, or the reverse: 75.6 mm (mesh 103.2 mm) asymmetric, 28.5 mm keyed, 49.0 mm IK pose to FK. Rest and wrist-only: 0.0 mm |
| Mixamo | FK forearm bent 40 and twisted 60 to `ik`: mesh 94.7 mm. FK elbow back 25: 140.0 mm. FK knee back 20: 136.0 mm. IK arm pole in front to `fk`: 272.5 mm |
| Others | Not run |

No fix was tested.

### 5.12 Targets beyond reach

| Rig and drag | Size |
|---|---|
| Rigify (v2 review), hand forward 0.5 H | Largest step 76.4 mm, ends 37.5 mm from the cursor. Hand up 0.35 H: 141.2 mm and 157.2 mm. With the pelvis free the first drag gives 7.2 mm and 0.3 mm, but drift rises (crouch start, 200 cycles: hand 8.7 to 74.9 mm, foot 16.1 to 217.7 mm) |
| Rigify (v3) | Step 46.6 mm, ends 36.8 mm from the cursor. Knee drag 0.5: ends 30.0 mm short |
| Auto-Rig Pro knee drag | 18.6 to 34.6 mm. The knee target is reachable only if the pelvis moves 130 to 190 mm, and the pelvis position hold stops it. Pelvis free: 0.4 to 0.5 mm |
| CloudRig, Rig Creator | 30.0 mm on the knee drag (the testers' quality rows; the cause was not checked on these rigs, the scenario is the same) |

The version 2 report's reason for the 52 mm knee jump ("when the target becomes unreachable") is wrong. It occurs at move 0 of the second drag, which starts with the target the first drag did not reach. Sub-steps do not help. A rule with a fade and a continuity guard was proposed in the review and not built. The fade alone (pelvis released beyond reach) was tried there as a diagnosis: hand forward 0.5 H, largest step 36.8 mm and miss 9.8 mm instead of 76.4 and 37.5; hand up 0.35 H, 73.2 and 129.3 mm instead of 141.2 and 157.2.

### 5.13 Drift over repeated drags, and the magnet as a cache

- **Version 1.** Reported drift was bounded only because the rest prior pulls everything home. That same pull collapses a posed character on the first touch of another joint (170 to 470 mm). The cause was found and fixed in version 2 (press-pose prior, press orientation).
- **Version 2 default (`press_e`).** Separate drags leave the redundant joints where the last drag put them. Weak cases remain: hand from the straight rest pose 271.8 mm after 200 cycles, from an extended arm 750.3 mm, foot from rest 128.6 mm, hips and chest from rest 29.9 and 32.9 mm (a straight leg is a singular pose). 7 of the 12 cases end below 20 mm, all from posed starts (7 of the 8 posed-start cases).
- **On the other rigs** the puppet drift of hips and chest is within 1 mm of Rigify's; the foot and the hand are not (Auto-Rig Pro foot 24.8 against 16.1 from the crouch; hand 91.8 to 135.3 mm at rest across rigs). It is the solver on the map's skeleton.
- **The return magnet is a pose cache.** The 0.0 mm after an exact return is the stored start pose bit for bit (12 of 12 on Mixamo, 4 of 4 per start on Rigify). The solver alone on the same leg is 0.8 to 31.3 mm at rest (hand, hips, foot, chest) and 0.1 to 8.3 mm from the crouch. Off-path returns: 3, 10 and 15 mm beside the stored place drift 0.0 mm, but the hand stops 3.0, 8.8 and 8.7 mm short of the cursor (a dead zone). 20 mm beside: 47.6 to 52.5 mm. 30 mm beside: 93.6 to 102.9 mm. The trail holds 24 entries and the first return off the start is at return 27 or 28 (the start place is evicted). With an unlimited trail the drift is 0.00 mm, which is the cache again. The magnet was not used in any window run.
- **Through the rig** (Rigify v3 map, crouch start, remembered pose): hand 83.5 mm, foot 16.1 mm. With the v2 map: 8.6 and 16.1 mm. The difference is the ball hand, which nothing holds.

### 5.14 Other defects found

| Defect | Rigs | Size | Fix tested |
|---|---|---|---|
| Version 1 rest-pose prior and rest-orientation pins collapse a posed character on any touch | Rigify | 100 to 470 mm (review), 189 to 503 mm (v2) | Yes, press-pose reference (R1, R2): 0.00 mm |
| Version 2 absolute write drops what the puppet cannot hold | Rigify (v2 review). In v3 the starts where the old write loses over 1 mm: 95 of 171 on Rigify, 90 of 148 on Auto-Rig Pro, 77 of 144 on CloudRig, 34 of 78 on Rig Creator, 48 of 159 on Mixamo | 17 to 174 mm mesh on a zero-length drag. A real hand drag moves pinned feet 31 to 35 mm | Yes, F1 relative write: 0.00 mm on 18 starts, feet 0.04 to 0.44 mm |
| Remembered pose ignores edits it cannot see | Rigify | Root moved 200 mm: 200 mm. Object moved 300 mm: 300 mm. Root turned 30 deg: 4987 mm | Yes, F2: 0.0 mm. Still 213 mm after an unlisted body control moved (v3) |
| State key holds joint positions only | Auto-Rig Pro, CloudRig | Twist-only and finger edits keep the remembered pose (no damage found). CloudRig: `HIP-Spine` moved keeps it on the tester's map | No |
| IK stretch switched off is not neutral | Rigify | Changes an existing animation by 96.8 to 150.3 mm. Reviewer's animation 115.9 mm, 29 of 30 frames. The tool never calls it, so the tool's IK number is the as-found 28.29 mm | A limit of the measurement, not of the tool |
| IK chain changes length | Rigify | Bones `ik_stretch` 0.1 with `use_stretch` on shorten the chain to 0.951 at a deep crouch: 4.3 to 28.5 mm. The `IK_Stretch` property does not control it | Measured: stretch off in memory gives 0.00 to 0.04 mm in 12 of 15 cases |
| Ankle limit changes the deepest crouch | Rigify | 42.9 deg reached. A 40 deg limit leaves the hips 7.6 mm short | No |
| Per-move lag | Rigify and all engines (section 8.2) | Up to 25.5 mm (v2), 47.03 mm (CloudRig, tester map) | Lag is the cost of writing every move |
| Two undo steps per drag | Rigify | The click fell through to selection with the Tweak tool | Yes, in the version 2 tester's window run: operator as a workspace tool, 3 drags need 3 undo presses, selection unchanged. The version 2 review did not check undo in a window |
| Hard-coded biped | Rigify | Joint ids, hinge set, topology, roles, drags | Partly: v2 builds the skeleton from the map. Roles and drags are still biped-shaped |
| Writer with Child Of or Armature parents | Rigify, Mixamo, Auto-Rig Pro, CloudRig | v1 writer 747 to 3275 mm off with Child Of, 3 to 208 mm with an Armature constraint; v2 writer the same as the parented rig | Yes (R3) |
| Unlisted body controls | Rigify (v3) | 22 to 89 mm on a touch (`hips`, `chest`, `tweak_spine`). A spine turned 30 deg: 8.83 mm | No |
| Hips drag from a foot control turned about its long axis | Rigify (v3) | Hips do not move: miss 88.8 mm | No |

## 6. Defects of the tests themselves

| Defect | Where | Effect |
|---|---|---|
| Starts were built only from what the map names: FK controls turned, IK targets and poles moved and turned, the body control moved, a few probed unwritten controls, combined and keyed poses. They never moved a control's location, turned the body control, used scale, used an in-between switch, or used keys past 180 degrees. | All four engine runs | Clean touch on Mixamo (0.025 mm), Auto-Rig Pro (0.0045 mm), Rig Creator (0.0051 mm). On wider starts: 30 to 96 mm |
| Touch looks only at the current frame. | Kit | It cannot see keys or Euler curves |
| Version 1 and 2 touch started only from poses the solver wrote. | Rigify v1, v2 | Reported 0.00 mm. The reviewer's user-made starts gave 17 to 174 mm |
| The unwritten-control probe skips deform-flagged controls, only moves controls up, and stops at 12 entries. | Auto-Rig Pro, Rig Creator, Mixamo | Rig Creator: 7 of 46 visible controls reached. Auto-Rig Pro: `c_thigh_b`, twist and finger controls skipped |
| The unwritten-control starts were built in FK. | Mixamo | Foot helpers act only in IK. In IK they move the foot 139 mm and 143 mm. The memory test's "two failures" were correct behaviour |
| The memory test set a property by assignment and a plain update. | Auto-Rig Pro | The edit showed only after the tool's write. The 420 mm was the edit itself. Against the evaluated edit the tool moves 0.002 mm |
| Memory rows mislabelled. | CloudRig | The order is root, CHST-Spine, HIP-Spine; the report swapped the last two |
| Starts set the spine to FK through the switch; the stored IK state was never tested. | CloudRig | Stored-state hand drag 7.87 mm on the tester's map |
| No IK starts were built (the map had no IK). | Rig Creator | 76 starts missing (78 instead of 144 to 171). The add-on's default IK state was never tested |
| `check` measures positions only. | Kit | A twist that moves no joint passes: `fk_arm_*.001` passes 0.5 of its twist, spine1 twist is 12.2 deg after a fit of 0.015 mm |
| `check` picks the control axis nearest the map axis, including an axis that does not turn the joint. | CloudRig (toe_L) | Reports 0.0 deg where the real value is 2.31 deg |
| `check` refuses a joint bone that is not a deform bone. | Auto-Rig Pro, CloudRig | The better maps cannot be checked |
| The within/beyond-limits split cannot see a start near a limit. | Mixamo, Rig Creator | A foot pitched 30 deg counts as "within limits" and stops the crouch |
| The knee scenario puts the target beyond reach with the pelvis held. | Rigify, Auto-Rig Pro; the same 30.0 mm on CloudRig and Rig Creator | The 18.6 to 34.6 mm knee miss is the test, not the rig |
| The keep test read the drag frame as damage. | Mixamo, CloudRig | The drag frame is the drag. Frames 5 and 16 change 40 to 50 % because the new key at 11 changes the curve. Real damage was elsewhere |
| The retimed generated-keys row is in the result files but was not reported. | Rigify (103.2 mm), Mixamo (107.05 mm) | The Auto-Rig Pro tester listed 103 mm as a failure of that rig |
| Version 1 mesh model was rigid per joint. | Rigify v1 | 43.7 mm. The skinned model gives 0.4 mm on the same crouch |
| Version 1 window clock: the draw stamp came from a redraw before the handler. | Rigify v1 | "Event to end of redraw" 15.4 ms had no redraw in it |
| Version 2 report says every result came after the last edit of its file. | Rigify v2 | False for `run_headless.py` by file times. No numeric effect found |
| Drift reported with the magnet. | Rigify v2 | "0.0 mm with the magnet" is the cache. The loop also started the next drag from the blended pose, which clears the trail |

## 7. What is specific to each rig

### 7.1 Rigify

- **IK stretch.** The IK chain bones have `ik_stretch` 0.1 with `use_stretch` on, so the chain shortens even when the target is in reach (ratio 0.951 at a deep crouch, 0.988 at the reach). Four chains can change length. The `IK_Stretch` property drives a Limit Distance only. With stretch off in memory the IK fit is 0.00 to 0.04 mm in 12 of 15 cases and 2.0 to 2.8 mm in the straight-leg step cases (the pole is undefined). The tool does not switch it off. Switching it off changes an existing animation by 97 to 150 mm.
- **Unlisted body controls.** `hips`, `chest` and `tweak_spine` move the torso control after a touch (67, 22, 89 mm). A spine control turned 30 deg is clamped at 26 deg and reads 4.2 deg less (8.83 mm).
- **Twist.** `DEF-spine.001` copies a tweak under `spine_fk`, then Stretch To the next tweak. The twist splits over 8 bendy segments. Thighs split the same way.
- **Knee axis.** The shin control's axis is 5.7 deg from the rest chain normal. Elbows and toes 0.0 deg.
- **Hips drag from a foot turned 30 deg about its long axis:** the hips do not move (88.8 mm). The kit author reads it as the foot orientation pin holding; this was not isolated or reviewed.

### 7.2 Auto-Rig Pro

- **Twist-split bones.** Upper arm and thigh each have two deform bones. The map's joint bone (`c_arm_twist_offset`, `thigh_twist`) carries no twist.
- **Result bones.** `arm.l/r` and `thigh.l/r` (blended FK/IK, heads at shoulder and hip) carry the full rotation.
- **Flat deform chain.** The deform bones hang under control bones or `c_traj`, so the anatomical parent cannot be read from the bone tree. 65 reference bones sit in the armature.
- **Length controls.** A length property on the FK and IK hand and foot controls, knee and elbow position controls, and an automatic stretch property. 51 properties on controls, 22 of which change the rest pose once evaluated.
- **IK.** The working IK is on the `*_nostr` twin (no stretch). The visible autostretch IK sits at influence 0. A chain scan says "can change length: true" for four chains that have no effect as found. Legs are straight at rest (841 mm long, hip to ankle 840 mm), so any target below the rest reach opens a gap.
- **Second thigh control.** `c_thigh_b` is deform-flagged and unweighted. Turned 25 deg it moves the pinned foot 5.13 mm in an IK hips drag.
- **Spine.** Two spine deform bones, no spine3 (the chest role is spine2). `root.x` and `spine_01.x` heads are 0.0000 mm apart, so the map has a zero-length segment. Whether this matters was not checked.
- **Body controls.** The mapped body control (`c_root_master.x`) moves the torso and leaves the IK targets. Two world-level controls move everything. A further hips bend control sits in a hidden collection.
- **Switch.** `ik_fk_switch` on the IK hand and foot controls, 0 = IK, 1 = FK. No pole enable.
- **Controls.** 94 selectable controls, the map writes 32. 52 of the other 62 change the mesh by over 1 mm.

### 7.3 CloudRig

- **Spine pivots.** `FK-Spine` pivots in the middle of the Stretch-To bone `DEF-Spine`, so it turns `DEF-Spine` by half and everything above by the full angle. `FK-Chest` turns `DEF-Chest` by half. The 0.5 is geometry, not a constraint fraction.
- **IK spine.** The file is stored with `Spine_ik` = 1. `FK-Spine` and `FK-Chest` are then overridden by Copy Transforms to the IK stretch bones. In the IK state `CHST-Spine` carries the spine rotation. `IK-Spine` and `IK-Chest1` rotation does nothing. The switch `Spine_ik` sits on the `Properties` bone, not on a limb.
- **Hips.** `HipsLower-Spine` turns pelvis and both legs, not the spine. The spine hangs under `TORSO-Spine`, the only control that turns the whole body.
- **ORG bones.** The true joint frame, roll included, is on the ORG layer. Maps that read ORG bones (LIKO) remove the roll read loss. Joints on the control pivots (PJO) fit FK to 0.00 mm but break in the IK state (59 mm).
- **Best single map, LIKO.** `FK-Spine` written to spine2 at gain 1, spine1 left to the solver's even share, the limb `ik.target` slot carrying `CHST-Spine` when `Spine_ik` is 1, ORG bones as read bones. Results: FK fit 6.33 mm at reach 0.5, 2.2 mm in the IK spine state, touch 0.23 mm worst on 151 kit starts, hand miss median 0.25 mm. This stretches the format.
- **Stretch.** A Limit Distance on `IK-M-Hand` and `IK-M-Foot` driven by `ik_stretch_*`, stored off. When the user's IK target is beyond the limit, the Limit Distance holds the real foot short of it.
- **Other.** Stretch-To twist bones with counter-rotation (0.10 of the roll on the first segment). `FK-Toes` turns the toe about X and Z (a side bend, dropped when read). All controls the map uses are Euler XYZ (tester's reading). No pole enable.

### 7.4 Rig Creator

- **Switch.** The IK/FK switches are four float properties, one per limb, in an object property group of the add-on (106 properties), not bone properties. 1.0 is IK (the stored value), 0.0 FK. Each drives the influence of Copy Transforms on `rot_arm_*` (3) and `rot_leg_*` (4).
- **Two stored states.** Constraints are stored in FK, property values in IK. Without the add-on the drivers read nothing and FK holds. With the add-on the property values take over and 14 of 21 FK controls (every arm and leg FK control) move no joint. The two states are 0.444 mm apart at rest.
- **Files do not survive the other state.** A shot keyed in IK with the add-on is 152.8 to 446.6 mm off on every frame without it. A shot keyed in FK without the add-on is 482.3 to 1108.0 mm off with it.
- **After a script sets the switch,** an update tag on the armature is needed before the rig shows it.
- **Spine.** Two chains joined at a stretch segment. `rot_spine_DOWN.001` (visible, Torso collection) turns `def_spine.002` (spine1) by 1.0 on all three axes about the spine2 head and carries the pelvis. The writer writes the pelvis controls after it, so world rotations come out right. The pelvis control `rot_spine_DOWN.002` turns about a point 130.1 mm (0.073 H) from the pelvis head, and the body control corrects it. Spine1 twist follows the pelvis through `cont_spine.002`.
- **Tweak layer.** 46 visible controls that move a joint are not written (30 are `cont_*` tweaks).
- **Eyes.** `rot_eye_*` has a Damped Track to a target that stays put when the head moves.
- **IK.** The leg IK has two constraints per leg under a foot roll stack (`rot_ik_leg_*`, Euler, not written). The tool's IK numbers need a wrapper outside the format, about 45 lines, that reads and writes the switch through the property group.
- **Cost.** 962 bones, 188 deform bones. One dependency update 4.6 to 5.0 ms against 0.83 to 0.89 ms on Rigify in the same conditions (5.5 times). Bones are 4.3 times, constraints 4.1 times, drivers 250 against 89. All of it is the armature. The tester's 7.3 ms and the Subsurf explanation were wrong.

### 7.5 The Mixamo add-on's control rig

- **Legs at full reach at rest.** The rest leg is bent only 5.5 deg and sits at 99.9 % of its reach. IK has no stretch, 500 iterations.
- **Double hips control.** `Ctrl_Hips` turns the whole body about the hips head. `Ctrl_Hips_Free` turns pelvis and legs about the waist, not the spine. The map lists one as the hips control and the other as the body control.
- **Foot roll stack.** The IK foot control is the root of a roll stack. The real IK target is `Foot_IK_target_*`. The IK foot aims at `Ctrl_Foot_01_*`, a child of the target control.
- **Unwritten controls.** `Ctrl_Master`, `Ctrl_Foot_01_*`, `Ctrl_FootRoll_Cursor_*`. The foot helpers act only in IK, where they move the foot 139 mm and 143 mm.
- **Switch.** `ik_fk_switch` on the IK hand and foot controls, 1 = FK, 0 = IK, a float that drives the FK constraint influence directly.
- **Constraints.** Parentless controls with Child Of: four IK targets (to `Ctrl_Master`), two leg poles (to the foot IK control), two arm poles (to `Ctrl_Hips`). Two FK arm controls have Copy Location from the clavicle control. Deform bones copy one bone each. Hand deform bones copy rotation only.
- **No joint limits** on FK controls. All 22 written FK controls are Euler XYZ.

## 8. Speed

All timings are indicative. Headless runs used `-t 1`. Other processes ran during several engine runs. The window harness used a timer, simulated events and draw callbacks. It is a CPU clock, not a GPU time.

### 8.1 Cost of one mouse move in the window

Variant (a) writes the rig every move. Variant (b) draws the skeleton as lines. Clock: handler start to the first draw callback after the handler ended. Median / p95 ms.

| Source | (a) light, 666 vertices | (b) light | (a) 170k | (b) 170k | (a) 680k | (b) 680k |
|---|---|---|---|---|---|---|
| Version 1 tester (the clock had no redraw in it) | 15.4 / 21.1 | 12.8 / 19.1 | not measured | | | |
| Version 1 review, default threads | 13.5 / 17.9 | 10.0 / 14.5 | 31.1 / 36.3 (subdivision before the Armature, overstated) | 9.9 / 14.5 | 53.6 / 69.1 | 9.8 / 14.0 |
| Version 2 tester, `-t 1` | 16.8 / 21.0 | 13.7 / 17.5 | 55.3 / 58.1 | 15.6 / 18.6 | 132.2 / 142.7 | 15.6 / 18.8 |
| Version 2 reviewer, `-t 1`, own drag path | 24.1 / 25.3 | 21.0 / 21.6 | 54.6 / 65.9 | 20.9 / 22.1 | 127.8 / 136.9 | 21.1 / 22.0 |
| Version 2 reviewer, with synchronous swap | 27.6 / 29.0 | 26.0 / 36.8 | 58.0 / 65.7 | 23.2 / 24.5 | 136.3 / 143.2 | 23.7 / 25.1 |

Parts of one move (version 2 tester, median): solver 10.8 ms, write 0.7 ms, one dependency update 1.7 ms (light), 12.1 ms (170k), 44.2 ms (680k). The reviewer's light rows are higher because the reviewer's drag path costs more solver time (handler 17 to 20 ms against 10.8 to 13.4 ms). The heavy (a) rows agree within 1 to 4 %. The draw-callback clock misses 3 to 9 ms that a synchronous swap shows. Heavy meshes are the light mesh subdivided and baked to plain mesh data with only an Armature modifier, so the weights are the subdivided weights. A redraw with nothing changed costs 9.7 / 13.6 ms. The version 2 window was not run with default threads.

### 8.2 Release, undo, lag

| Item | Value |
|---|---|
| Release (fit and keys), light | 10.2 ms plus 0.5 ms keys (v2, 4 updates, 69 channels); 8.8 ms (v1 review) |
| Release at 170k / 680k | 48 and 58 ms / 120 and 150 ms (v1 review, default threads) |
| Undo, light / 170k / 680k | 15 / 22 / 39 ms (v1 review, default threads). 25.4 and 56.0 ms at 170k and 680k (v2 tester, `-t 1`) |
| Lag during a drag, FK, mesh max | 38.8 mm (v1 review), 25.5 mm (v2), 29.46 mm (Rigify v3), 25.6 (Mixamo), 18.3 (Auto-Rig Pro), 47.03 (CloudRig tester map), 9.6 (Rig Creator) |
| Snap on release | 0.0 to 0.7 mm for drags that end at rest. A release in mid-motion snaps by up to the lag |
| Solver per step, headless | 5.5 to 6.6 ms median, p95 up to 17.2 ms (four engine runs). 7.1 ms median in the version 1 window, 10.8 ms in the version 2 window |

### 8.3 Dependency update per engine rig, headless

| Rig | 666 vertices | 170k | 680k | Note |
|---|---|---|---|---|
| Rigify v3 | 1.1 ms | 12.3 ms | 45.4 ms | Reference |
| Mixamo control rig | 0.49 ms | 7.9 ms | 29.2 ms | |
| Auto-Rig Pro | 1.48 ms | 14.9 ms | 50.9 ms | |
| CloudRig | 2.43 ms | 20.18 ms | 70.93 ms | Other testers ran at the same time |
| Rig Creator, tester | 7.3 ms | 20.4 ms | 57.6 ms | Other tests ran at the same time |
| Rig Creator, reviewer | 4.6 to 5.0 ms | not repeated | not repeated | Rigify in the same conditions 0.83 to 0.89 ms. The mesh adds nothing |

On the 962-bone Rig Creator rig one write plus update per drag step in the fit test is 5.4 to 8.0 ms median. With the solver (6.6 ms) one step costs about 12 to 15 ms.

## 9. Rig facts the map could not carry

This section lists rig facts that the runs needed and that the map format could not hold, each with the finding that shows it. It states no design.

| Rig fact the runs needed | Finding that shows it |
|---|---|
| For each joint: the bone that gives its position, the bone that gives its full rotation (not always a deform bone), and its anatomical parent. The deform chain is flat on Auto-Rig Pro and parents do not follow anatomy on Rig Creator | 5.10; 7.2; 7.3 |
| For each hinge: the axis measured from the rig's own control. The knee axis was 5.7 deg off on Rigify, Auto-Rig Pro and CloudRig, and the elbows 11.0 deg off on Rig Creator | Map corrections in section 4 |
| For each animator control: the free channels (rotation, location, scale), the rotation mode, which joint each channel moves and by how much, in which switch state | 5.1; 5.3; 5.7; 7.3; 7.4 |
| Controls that turn several joints by a fraction, and the pivot of each control | CloudRig spine fractions (7.3); Rig Creator pelvis pivot 130 mm (7.4) |
| Controls that are inert or overridden in a state | CloudRig `FK-Spine` under `Spine_ik` 1; Mixamo foot helpers act in IK only |
| Body, world and trajectory controls kept apart, and which of them carry rotation the animator owns | 5.2; 7.2 (the Auto-Rig Pro body control against its two world-level controls) |
| Which visible collections hold animator controls | Auto-Rig Pro `c_root_bend.x` is hidden; Rig Creator 46 visible unwritten controls |
| Per limb: the switch (a bone property, or an RNA path and the add-on it needs), its FK and IK values, and whether it blends | 5.4; 7.4 |
| Per limb: the working IK chain, the constraint's real target and pole, the controls and bones between them, whether IK stretch can change length, the property for it, and the rest reach | 5.5; 7.1; 7.2; 7.3; 7.5 |
| Parent spaces, pole parents and follow properties | CloudRig `ik_parents_*`; Auto-Rig Pro `pole_parent` |
| The properties that change the pose, and whether each changes lengths, twist only, or parts outside the puppet | 5.7; Auto-Rig Pro 51 properties |
| Length and scale inputs | 5.7 |
| The state the file opens in, with and without the add-on | 7.4 |
| Aim targets on deform bones (eyes) | 7.4 |
| Joint limits as the rig has them. Mixamo has none on its FK controls; Auto-Rig Pro locks two axes of its elbow and knee controls; the others were not read | 5.8 |
| The rest reach of each limb and whether anything takes up a gap | 5.5; Mixamo legs at 99.9 % of reach |
| Tweak controls, listed as not written but moving joints | 7.4 |

## 10. What the reviews overturned

Tester conclusions that must not be treated as findings. Each was checked against the review.

| Source | Tester or earlier conclusion | Reviewer's result |
|---|---|---|
| v1 | IK fit error is shrinking segments | The cause is Rigify's IK stretch (`ik_stretch` 0.1, `use_stretch` on). The `IK_Stretch` property does not control it |
| v1 | Touching another joint collapses the pose because of a weak pull to rest | Two causes: the rest prior is not weak for free joints (about 23 % per iteration up to the cap of 15), and foot orientation pins hold the rest orientation |
| v1 | Repeat drift is bounded (4.5 mm hips, 17 mm hand) | Unfinished convergence, bounded only by the same pull. With the press prior it accumulates: 41 mm (hand) and 264 mm (hips) after 50 cycles |
| v1 | Snap on release at most 2.9 mm | That is a drag that ends at zero speed. During a drag the written rig lags the settled rig by up to 38.8 mm |
| v1 | Event to end of redraw 15.4 ms | The draw stamp came from a redraw before the handler. Corrected: 13.5 ms (light), 31 ms (170k), 54 ms (680k) |
| v1 | One undo step per drag | Two (the click fell through to selection) |
| v1 | The hard 50 deg ankle limit changes nothing | The crouch reaches 42.9 deg. A 40 deg limit leaves the hips 7.6 mm short |
| v1 | Generated keys fix the FK slip | IK keys are the answer. Generated keys break on any later edit (8 to 86 mm; 103 to 107 mm on retiming) |
| v2 | Touch 0.00 mm with the press-pose prior | True only on poses the solver wrote. On user-made poses: 17 to 174 mm of mesh. Real drags move pinned feet 31 to 35 mm |
| v2 | The remembered pose is safe | It ignores root, object and unlisted edits (200, 300 and 4987 mm) |
| v2 | IK about 2 mm with stretch off | Switching it off changes an existing animation by 116 mm. The tool's number is 28 mm |
| v2 | The return magnet gives an exact return | It is a cache: bit for bit the stored pose. Off-path returns drift. A trail of 24 evicts the start place |
| v2 | The 52 mm knee jump happens when the target becomes unreachable | It happens at move 0 of the second drag, a test artefact |
| v2 | Worked map: hands `fixed`, knees `chain_normal` | Hands lose wrist poses (104 mm). The knee axis is 5.7 deg off. Corrected in the v3 guide and map |
| v2 | Every result came after the last edit of its file | False for `run_headless.py` |
| Mixamo | Touch is clean (0.025 mm) | Clean only on the kit's starts. Moved FK control locations: 30 to 50 mm. Turned `Ctrl_Hips`: 30 deg and 67 to 293 mm of control change. Euler keys past 180 deg: 0.5 to 2.0 m |
| Mixamo | The hips-drag foot move is a guess (leg at full reach) | Cause proven: the foot hangs short of its target by the gap and moves by exactly the gap. The rig alone does the same |
| Mixamo | 2 of 7 memory edits failed | Correct behaviour: the edits change nothing in FK, where the test runs. In IK 8 of 8 are right |
| Mixamo | Foot turn on X fails "about the long axis" | X is the pitch axis. The ankle box (0.8 rad) copied from Rigify stops the crouch |
| Mixamo | Keep "whole body 44 to 110 mm" is damage | It is the drag and the new key's interpolation. Real damage is the body-control reset and Euler flips |
| Auto-Rig Pro | Touch 0.0045 mm, cleaner than Rigify because of one control per joint | Partly the rig, partly the start set. Moved FK controls: 53.6 mm. Turned body control: poles 321 mm |
| Auto-Rig Pro | 420 mm after a property edit | Test artefact (no dependency update). Against the evaluated edit: 0.002 mm |
| Auto-Rig Pro | The knee-drag miss is the puppet (limit) | The target is unreachable with the pelvis held. Pelvis free: 0.4 to 0.5 mm |
| Auto-Rig Pro | Cause of the 88 mm pinned foot move "not proven" | Proven: the gap. Rig alone 89.4 mm |
| Auto-Rig Pro | Hips drag after an IK foot turn "moves a pinned foot" | The pinned foot moves 0.45 mm. The hips do not move (foot box limit) |
| Auto-Rig Pro | FK hold after retiming (103 mm) is an Auto-Rig Pro failure | Rigify has 103.24 mm for the same row |
| Auto-Rig Pro | No Euler flips (nothing over 150 deg) | The check keyed puppet poses. With user keys: 6 to 59 deg per frame, 94 to 890 mm |
| Auto-Rig Pro | The upper arm joint bone "costs 1.5 to 22.4 deg of twist" | It carries 0.0 deg of the twist, and the thigh bone is the same. Result bones fix it |
| CloudRig | The spine does not fit | A kit defect for gains other than 1, plus the map choice. A better map inside the format gives a 0.25 mm hand miss and 0.00 touch on spine starts (0.23 mm worst on all 151 kit starts) |
| CloudRig | Gain 2.0 is the right inverse | The worst of the honest choices: 100.2 mm, against 6.33 mm with the gain defect patched |
| CloudRig | "Roll is lost on write" | The write is right. The loss is on read (3.0 of 30 deg) |
| CloudRig | "FK-Shoulder.R is overridden by a constraint" | The writer's own misprediction from the gain defect |
| CloudRig | Memory rows (HIP-Spine and CHST-Spine) | Labels swapped. The 198 mm is the gain defect |
| CloudRig | Keep "other joints 40 to 134 mm because spine controls are rewritten" | The figure includes the dragged hand (107.3 mm) and the solver's own upper-body motion |
| CloudRig | The hips cannot be written ("not expressible") | Expressible with relative writes. Hips drag miss 1.33 mm on every map |
| Rig Creator | `spine1` has no control | `rot_spine_DOWN.001` turns it. With one more map line: check 2 problems to 0, FK fit 32.7 to 0.015 mm, hand miss median 3.0 to 0.033 mm |
| Rig Creator | The pelvis control pivot costs 35.9 mm | The pivot is real (130.1 mm) but the body control corrects it. The 35.9 mm came from the unwritten `spine1` |
| Rig Creator | With the add-on the rig cannot be driven | True only in the stored state. Set to FK, the same map gives identical numbers. With a wrapper and an IK map the IK state drives as well as Rigify |
| Rig Creator | Touch is clean | Clean on the kit's starts. Moved FK controls: 31 to 33 mm. Turned body control: 26 to 96 mm |
| Rig Creator | The hips-drag miss of 86.8 mm is the toe clamp | Not the toe: opening the toe changes nothing. It is the straight-knee lock |
| Rig Creator | Update cost 7.3 ms because of 962 bones and a Subsurf modifier | 4.6 to 5.0 ms. The armature alone costs 5.0 ms. The modifier is off in the viewport on both rigs |
| Rig Creator | Euler flips not applicable | The quaternion form exists: wrong sign past 180 deg |

## 11. Not checked

- The version 3 Rigify reference run as a whole: no review. Rigify against the starts the later reviewers used: moved FK control locations, a turned body control, keys past 180 deg, scale, in-between switch values.
- CloudRig: moved FK control locations (5.1). Rig Creator: IK keys over time (no IK in the tester's map).
- A proper fix for location zeroing, body rotation reset, Euler and quaternion continuity, the IK target gap, gains, scale, limits, mixed switch values and flipped-mode limbs. Only diagnosis patches and map variants were run.
- Windowed runs for version 3 and for the four engines, real mouse input, GPU time beyond draw callbacks, default threads in the version 2 window, production meshes (the heavy meshes are this mesh subdivided and baked), the operator in a window with the fixes, the magnet in a window.
- Undo, selection and the `fk` and `ik` write modes in a window for version 2 and version 3.
- Other subjects of the test file (heavy biped, tail, dog, wings, hands, heads), the other six Rig Creator human bodies, fingers, face, tails.
- Interpolation other than Bezier, NLA, the written keys in an unmodified Blender.
- Auto-Rig Pro: the zero-length hips to spine1 segment as a cause, turning `c_thigh_b` by hand against the tool, `fix_roll` on a posed foot.
- Rig Creator: IK fit above 5 mm with stretch off (13.6 mm, not isolated), the add-on's own operators and update callbacks, quaternion sign on IK targets and poles.
- CloudRig: spine twist read from the B-bone curve or the ORG `Spine` and `Chest` bones, LIKO's even-share assumption beyond 0.5 H, IK stretch turned on.
- Mixamo: whether the hips-drag failure on the combined IK start comes from one puppet limit (only opening all limits removes it).
- Which joint carries the 5 deg IK twist in the Rigify crouch with stretch off.
- Foot roll combined with a target out of reach.
- Joint limit accuracy of the Rigify table, and the soft ankle penalty.
