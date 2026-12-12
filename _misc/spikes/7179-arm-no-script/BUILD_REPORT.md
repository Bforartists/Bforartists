# #7179: an arm rig with no script in the file

Programs: Bforartists 5.3.0 (Blender 5.4.0 Alpha core, build of 8 December) and plain Blender 5.4.0 Alpha (daily 4fbd8b2332fd). Both only headless, `-b -Y --factory-startup`, scripts auto-run off. Plain Blender prints "File written by newer Blender binary (504.14), expect loss of data!" on every open of the file. It is known and harmless; it is not repeated below.
All paths are relative to the work folder. Every number comes from a test in `tests/`, logged in `logs/`, stored in `results/`.

## 1. Overview

A torso stand (three FK spine bones) with a left arm was built from data (a recipe plus landmarks from the light biped) into `blend/arm_noscript.blend`: 17 bones (8 deform), 11 constraints, 6 drivers, 234 mesh vertices, **0 text blocks, 0 actions, 0 widgets, no Python driver**. It has a one-slider IK/FK switch and a three-space parent switch (World, Chest, Hips) for the IK hand. A description of the rig (ids, parts, joints, switch and follow properties) is stored in plain custom properties on the armature data, its bone collections and its bones. Four generic operators in `code/bfa_rig_ops.py` (outside the file) snap, switch and change parent by reading only that description.

**Independent review.** A separate reviewer re-ran the file and the operators and gave the verdict **ready with warnings** (`review/REVIEW.md`). Patched afterwards, in `code/bfa_rig_ops.py` and `code/build_rig.py`: D1 (parent menu with another bone active), D2 (spine bone active: empty panel, KeyError), D3 (Switch to IK while in IK moved the arm), D5 (straight-limb pole direction with a turned or scaled object), D6 (Symmetrize copies the ids: the operators now refuse and the panel says why), D9 (the `ik` UI default was 0), D10 (the reported residual now measures the deform bones). Also done: the operator ids now say what the button labels say. Remaining: D4 (the IK arm cannot straighten, a recipe limit), D7 (auto-key inside an animation), D8 (no keep-pose switch from a half blend; design decision), D11 (description fields are editable in the Custom Properties panel; an edited id breaks the snap silently).

- **Question 1, are properties, constraints and drivers enough for an arm?** Yes for the IK/FK switch and the parent switch. Bforartists and plain Blender (auto-run off) gave identical bone matrices and identical mesh vertices in all 9 states, largest difference 0.0 mm. Limits: a twist of the FK forearm cannot be carried by the IK chain (22.27 degrees on one deform bone after FK to IK), and neither can a sideways elbow bend (26.4 degrees); upper arm twist and hand twist alone are carried (0.0 degrees). The IK elbow cannot straighten past its rest bend (D4). The forearm twist bones still fail at large sideways wrist bends (section 3.8).
- **Question 2, which driver expressions run with auto-run off?** Of 111 tested, 99 run as simple expressions (no Python), 4 more (`**`, `%`, `//`) run through Python's restricted mode, 8 are blocked (6 of them set the auto-run warning; `v ^ 2` and `v[0]` fail as ordinary TypeErrors and set none). `min` and `max` work. Same result in both programs. All 6 drivers of the rig are in the first group. Table: `EXPRESSIONS.md`.
- **Question 3, can one set of generic operators do snap and parent switch?** Yes for single static poses on this rig. Snap FK to IK (FK controls take the arm's pose) leaves at most 0.0012 mm in the deform bones; Snap IK to FK leaves at most 0.047 mm with the metric of the tests (head and a point 1 m along the bone) and 0.0114 mm with the real bone tails, except a straight FK elbow (13.83 mm / 3.44 deg, D4) and twisted FK poses (rotation, see above). The keep-pose parent switch leaves at most 0.0011 mm on the hand control. It does not hold from a half IK/FK blend (D8) or inside an animation (D7). Only this one rig was tried, so "any rig" is not shown.
- Hops (longest constraint/driver chain to a deform bone): 4 with the parent switch, 3 without; 0 deform bones over 4 (section 3.6).

## 2. Artist level

🦴 **What you see.** One armature `Arm` with a small torso (three spine bones) and the left arm. The mesh is the torso, neck, head and left arm of the light biped, bound with automatic weights. Nothing hidden in the file: no script, no helper objects, no animation.

🎚️ **The IK/FK slider.** The property `ik` on the hand control `ik_hand.L` (Bone tab, Custom Properties). 1 is IK (the hand control, `ik_arm_pole.L` as elbow aim), 0 is FK (the three `fk_*` bones are rotated by hand). In between it blends the two. Three drivers copy the one number into the three blend constraints. No Python.

📌 **The parent dropdown.** The property `parent` on the same bone is a dropdown: World, Chest, Hips. It decides what the IK hand follows. The raw switch (changing the dropdown by hand) makes the hand jump to the new space: with the torso turned 25 degrees and 20 degrees, World to Chest moved the hand control 281 mm, Chest to Hips 31 mm, Hips to World 289 mm. That is on purpose: it shows why the button exists.

🧲 **The buttons (sidebar, tab Rig, only with the operators loaded).**
- Snap FK to IK (operator `bfa_rig.snap_fk_to_ik`): the three FK bones take the pose the arm shows now. Use it before going to FK.
- Snap IK to FK (`bfa_rig.snap_ik_to_fk`): the hand control and the elbow aim take the FK pose. Use it before going to IK.
- Switch to FK / Switch to IK (keep pose): snap, then move the slider. No jump from the pure IK or pure FK state. Pressing Switch to IK while already in IK now does nothing. From a half blend (`ik` 0.5) it still jumps: 44.9 mm to FK, 243.5 mm (39.9 deg) to IK, because the blended chain is not a pose either side can copy (D8, design decision).
- Parent: World (a menu): pick a space and the hand stays where it is in the world.
- With auto-key on, the changed controls and the switch value get one key at the current frame (on the armature's own action). Inside an existing animation the frames before that key drift: up to 92.5 mm (IK/FK switch) and 320.3 mm (parent switch) in the reviewer's test (D7, design decision: the old values are not keyed on the previous frame).
- The panel and the menu work with any bone of the arm or the spine active (patched). Clicking the hand control first is still a good habit.

🪢 **In plain Blender (no operators loaded).** The slider and the dropdown work from the Custom Properties panel and the arm moves exactly as in Bforartists. The Rig tab and the buttons do not exist. Nothing is reported as an error. The jump on a raw parent change is the same.

⚠️ **Rough edges.**
- Turning the FK forearm about its own axis is lost when you snap to IK (22.27 degrees, shown on the upper arm bone, because the IK chain turns the whole plane to keep elbow and wrist in place); an elbow bent sideways loses 26.4 degrees. Upper arm twist alone and hand twist alone are kept (0.0 degrees). Positions are right in all cases. Turning the pole by hand can lower the rotation error to 13.5 degrees but moves the elbow 17.0 mm (reviewer, group C): the operator keeps the positions.
- The IK arm cannot straighten past its rest bend of 6.3 degrees (the limit `ik_min_x = 0` is measured from the bent rest, D4): FK to IK from a truly straight elbow leaves 13.83 mm and 3.44 degrees. Fix proposed, not applied: `ik_min_x` = minus the rest bend.
- The description fields are plain custom properties: they show and can be edited in Bone > Custom Properties (13 `bfa_rig_*` fields on `ik_hand.L`). Editing an id breaks the snap without a message (D11). Symmetrize or Duplicate copies the ids: the operators then refuse and the panel says "Bones share description ids (copied bones?)" (D6); the format still needs a rule for copied ids.
- With a wrist bent sideways by 80 degrees, the twist bones of the forearm flip while the hand is turned about the forearm (section 3.8). A one-setting fix (Euler order XZY) is built as an experiment and is not in the delivered file.
- Dragging the dropdown never blends between spaces (the property is a whole number).
- The elbow aim (pole) stays parented to `root`: it does not follow the chest. Open point.
- The dropdown's look in the Custom Properties panel and the whole sidebar panel were not seen on screen (see "not checked").

## 3. Technical

### 3.1 The file

| item | value (measured by `tests/t1_content.py`, both programs) |
|---|---|
| objects | 2 (armature `Arm`, mesh `Arm mesh`); data `Arm` |
| bones / deform bones | 17 / 8 (3 spine, 5 arm: upper arm, upper arm twist, forearm, forearm twist, hand) |
| constraints | 11: Copy Transforms 6, Copy Rotation 3, IK 1, Armature 1 |
| drivers | 6: 3 Sum (influence of the three IKFK constraints), 3 Scripted with simple expressions (`clamp(1 - abs(v - k))`, k = 0, 1, 2, weights of the Armature constraint) |
| text blocks / actions / custom shapes | 0 / 0 / 0 |
| bone collections | 7: FK, IK, Mechanism, Deform, Controls (as before), plus part collections `Arm.L` and `Spine` |
| custom properties (pose bone `ik_hand.L`) | `ik` (float 0..1, value and stored UI default both 1.0 after the D9 fix; before it the UI default was 0.0 and "Reset to Default Value" gave FK), `parent` (int 0..2, UI default 0, items WORLD, CHEST, HIPS); defaults read back in both programs (`ik_property_ui`, `parent_property_ui` in `results/t1_*.json`) |
| mesh | 234 vertices, 8 vertex groups, 0 unweighted vertices; Armature modifier + Subdivision (viewport off) as in the source |
| size | about 69 kB |
| auto-run warning after opening (`bpy.app.autoexec_fail`) | False in both programs |
| operators module / panel present in the plain program | no / no (`bpy.ops.bfa_rig` and `VIEW3D_PT_bfa_rig` absent) |

The enum property: `id_properties_ui(...).update(items=...)` works in both programs. The stored UI data reads back as min 0, max 2, items WORLD/CHEST/HIPS with values 0/1/2 (`results/t1_bfa.json`, key `parent_property_ui`). The int 0..2 fallback was not needed. Whether the Custom Properties panel draws it as a dropdown was not looked at (not checked).

### 3.2 Description written by the build

15 ids (13 bones, 2 parts), 21 reference fields (the builder's own test counted 20; the reviewer also counts `bfa_rig_pin`), all resolve, every id appears once (`description_check`, both programs).
- Armature data: `bfa_rig_version = 1`, `bfa_rig_prov = "kit"`, `bfa_rig_source = "kit"`, `bfa_rig_body` = id of `root`. `root` is the only candidate in this rig, it is the control that translates the whole stand.
- Part `Arm.L`: kind `arm`, side `L`, pin and switch bone = `ik_hand.L`, switch path `["ik"]`, switch FK value 0.0, reset value 1.0, prov `kit`.
- Part `Spine`: kind `spine`, side `C`.
- Controls of `Arm.L` (index, joint, mode, role, takes): `fk_upper_arm.L` (0 shoulder fk joint rot), `fk_forearm.L` (1 elbow fk joint rot), `fk_hand.L` (2 wrist fk joint rot), `ik_hand.L` (2 wrist ik joint both), `ik_arm_pole.L` (1 elbow ik pole loc). Each holds the id of its deform bone.
- Controls of `Spine`: `spine_1` to `spine_3` (joints spine1 to spine3, takes rot, deform bone = itself).
- Referenced-only bones (id fields only): `root`, `DEF-upper_arm.L`, `DEF-forearm.L`, `DEF-hand.L` (the deform bones the controls point at) and `ik_hand_m.L` (the IK target). The two twist deform bones are not referenced and carry nothing.
- On `ik_hand.L` (follow fields from the additions note): `bfa_rig_follow_bone` = its own id, `bfa_rig_follow_path = '["parent"]'`.
- Ids are random-looking integers from a seeded generator (`--seed`, default 7179), so a rebuild gives the same file.

**What the description needed that the note does not have**
1. `bfa_rig_ik_target` (proposed in the additions note, not in the note itself). Written on `ik_hand.L`, pointing at `ik_hand_m.L`. In this arm it is not needed by the snap: `ik_hand_m.L` and `ik_hand.L` have the same rest matrix, so "via" the FK control gives the same result. Written so the proposed field is exercised.
2. The IK value of the switch. The note has the FK value and the reset value. The operator derives the IK value as the reset value, or 1 minus the FK value when the two are equal. A rig whose IK value is neither 1 nor the reset value is not described.
3. The meaning of the follow value. The note stores bone and path of the follow property, not which value is which space. The panel reads the names from the property's own UI data (the enum items). A plain int or a float weight has no names. A field for it is missing.
4. The parent switch itself is "not described" in the note (3.5). The operator needed nothing more than follow bone and path (measured method), so the targets and weights stay in the file's Armature constraint, as the note proposes.
5. For the pole rule the operator needs the chain around the pole's joint. It takes it from `bfa_rig_index` (the neighbours index - 1 and index + 1 of the FK controls). That holds for a two-bone limb; a three-bone IK is not covered.

### 3.3 State comparison, Bforartists against plain Blender (`tests/t2_states.py`, `results/t2_compare.json`)

For each state: world head and tail of all 17 bones, world matrix elements, and 234 evaluated mesh vertices. Largest difference:

| state | bones (mm) | vertices (mm) | matrix element |
|---|---|---|---|
| 00 rest | 0.0 | 0.0 | 0.0 |
| 01 IK hand moved (-0.15, 0.10, 0.20) m, turned 30 deg about world Z | 0.0 | 0.0 | 0.0 |
| 02 pole up 0.1 m | 0.0 | 0.0 | 0.0 |
| 03 `ik` = 0.5 | 0.0 | 0.0 | 0.0 |
| 04 `ik` = 0, FK rotated 30/40/20 deg about local X | 0.0 | 0.0 | 0.0 |
| 05 torso posed (spine_3 25 deg X, spine_1 20 deg Z), parent World / Chest / Hips | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 | 0.0 |
| 06 parent Hips, hand moved and turned | 0.0 | 0.0 | 0.0 |

The two programs ran the same Blender core, so identical results are expected. The states do differ from each other (check on the Bforartists data: DEF-hand.L moves 134.6 mm from state 02 to 03, 410.8 mm from 03 to 04).
Raw parent switch jumps in state 05 (before any operator), head position in mm: ik_hand.L / DEF-hand.L / DEF-forearm.L: World to Chest 281.1 / 197.0 / 102.5; Chest to Hips 30.7 / 30.6 / 16.1; Hips to World 289.1 / 205.8 / 106.2.
A finding on the way: writing a custom property from Python leaves the drivers and the blend as they were until the object is tagged (`rig.update_tag()`). The first run of the test showed identical states for 02 and 03 and 0.0 jumps. The test and the operators now tag.

### 3.4 Snap, parent switch, switch-and-snap (`tests/t3_operators.py`, Bforartists, `results/t3_operators.json`)

Two metrics. "Deform residual (test metric)" = largest distance of the head or of a point 1 m along each deform bone's axis (the tests of the first build called this "head or tail"; it is not the real tail), plus the largest rotation difference, between the pose before and after, with the other mode switched on. "Real tail" = the same with the actual bone tails (about 4 times smaller for these bones). The operator's own report now uses the real tail and measures the deform bones (D10; before, it measured the control against its wanted matrix and reported 0.0002 mm for a case that was 13.8 mm off).

Operator ids now match the labels: `bfa_rig.snap_fk_to_ik` = button "Snap FK to IK" (FK controls move), `bfa_rig.snap_ik_to_fk` = button "Snap IK to FK" (IK hand and pole move). Test names below use the button labels.

| case | test metric mm | deg | real tail mm (operator report) |
|---|---|---|---|
| Snap FK to IK: hand moved and turned, pole up | 0.00096 | 0.0 | 0.00096 |
| Snap FK to IK: torso posed, hand on World | 0.00076 | 0.0 | 0.00048 |
| Snap FK to IK: torso posed, hand on Chest | 0.00059 | 0.0 | 0.00025 |
| Snap FK to IK: torso posed, hand on Hips | 0.00060 | 0.0 | 0.00025 |
| Snap FK to IK: hand turned 80 deg about the forearm axis, wrist bent | 0.00119 | 0.0 | 0.00108 |
| Snap IK to FK: pose 30/40/20 | 0.04741 | 0.0 | 0.01143 |
| Snap IK to FK: same plus twist about the bone axes (35, 25, 50 deg) | 0.04109 | **22.27** | 0.00978 |
| Snap IK to FK: with twist, torso posed, hand on Chest | 0.04451 | **22.27** | 0.01089 |
| Snap IK to FK: with twist, torso posed, hand on Hips | 0.04042 | **22.27** | 0.00948 |
| Snap IK to FK: rest pose of the FK arm, torso posed, hand on Chest (this is NOT a straight elbow: the rest bend is 6.3 deg) | 0.00098 | 0.0 | 0.00060 |
| Snap IK to FK: a truly straight FK elbow (reviewer, `review/results/r3b_straight.json`, and group J of the re-run) | | 3.44 | 13.83 |

The 22.27 degrees are on `DEF-upper_arm.L` (22.27), its twist bone (9.77), `DEF-forearm.L` (3.72) and its twist bone (1.86). Positions match. The independent review isolated the cause by twisting one bone at a time: forearm twist alone gives the full 22.27 degrees, upper arm twist alone 0.0, hand twist alone 0.0, an elbow bent sideways by 20 degrees 26.4. The IK chain locks the Y and Z axes of the forearm and has no twist channel, so a forearm twist (or a sideways bend) cannot be reproduced; the solver turns the plane of the arm instead. A limit of the rig recipe, not of the operator, as long as positions come first.

The straight elbow (D4): the IK elbow limit `ik_min_x = 0` is relative to the rest pose, which is bent 6.3 degrees, so the IK arm stays at 6.316 degrees even with the hand out of reach. From a truly straight FK elbow, Snap IK to FK leaves 13.83 mm and 3.44 degrees (elbow 13.8 mm off, wrist 0.76 mm short); with a 0.5 degree bend 12.7 mm and 3.17 degrees; from 10 degrees on exact. The re-run with the object turned 90 degrees and scaled 1.5 gave the same 13.83 mm / 3.44 degrees (the unpatched pole rule gave 77.1 degrees there, D5).

Parent switch with keep pose, torso posed (spine_3 25 deg X, spine_1 20 deg Z), hand moved and turned, run with `ik` = 1 and `ik` = 0:

| switch | hand control mm / deg | deform bones mm / deg (ik = 1) |
|---|---|---|
| World to Chest | 0.00024 / 0.0 | 0.00031 / 0.0 |
| Chest to Hips | 0.00027 / 0.0 | 0.00018 / 0.0 |
| Hips to World | 0.00030 / 0.0 | 0.00024 / 0.0 |
| World to Hips | 0.00107 / 0.0 | 0.00287 / 0.0 |
| Chest to World | 0.00030 / 0.0 | 0.00018 / 0.0 |

(With `ik` = 0 the deform bones do not move at all, 0.0 mm.)
Switch-and-snap (test metric): IK pose to FK 0.00096 mm / 0.0 deg, with the hand on Chest 0.00095 / 0.0; FK pose with twist to IK 0.04109 mm / 22.27 deg, with the hand on Hips 0.04042 / 22.27 (the same twist limit as above). Operator-reported parent switch residual (deform bones, real tail): at most 0.0012 mm, 0.0 deg. Caveats from the review: from a half blend (`ik` 0.5) Switch to FK leaves 44.9 mm and Switch to IK 243.5 mm / 39.9 deg (317 mm at vertices); that is design decision D8 (FK to IK reads the FK controls, not the visible pose). Switch to IK pressed while in IK moved the arm 437 mm / 60 deg before the patch; after it, 0.0.

Auto-key on (one run at frame 10: `switch_ikfk` to FK, then `switch_parent` to Chest):
- Keys went to one action (`ArmAction`) assigned to the armature OBJECT, 17 F-curves, one key each at frame 10: rotation of the three FK controls, location and rotation of `ik_hand.L`, the properties `ik` and `parent` (`pose.bones[...]["ik"]`).
- Armature data has no animation data, the mesh object and mesh data have none; one action in the file; every path starts with `pose.bones[`.
- Replay (frame 1, then frame 10): deform bones 0.0 mm / 0.0 deg from the state after the operators. This holds for a single key only. Inside an animation (all controls keyed at frame 1, the switch at frame 10) the switch frame is exact (0.0005 mm) but earlier frames drift: Switch to FK up to 92.5 mm at frame 6, parent World to Chest up to 320.3 mm at frame 9 (reviewer, `review/results/r3_bfa_patched.json` group F; D7, design decision: only the current frame is keyed).

Panel (`tests/t3b_panel.py`, recording layout, no window; the review found it only covered `ik_hand.L` active): `draw()` runs in all three dropdown states, every operator button and the menu carry an icon, no label carries an icon, the panel's `poll` is true in Pose Mode and false in Object Mode. This is not a visual check.

### 3.4b Re-run of the reviewer's operator script on the final code

`review/scripts/r3_operators.py` was read, not edited. Because the operator ids were renamed after it was written, a copy with only the two ids swapped was run (`tests/r3_operators_idswapped_copy.py`, `tests/r6_symmetrize_idswapped_copy.py`; results `results/review_r3_bfa.json`, `review_r3_blender.json`, `review_r6_bfa.json`). 467 numbers; against the review's "after" column (`review/results/r3_bfa_patched.json`) 355 numbers have matching keys after mapping the swapped ids and **none differs by more than 0.001** apart from the operator-reported values, which changed on purpose (D10). Bforartists and plain Blender: 467 of 467 numbers identical.

| review case | review "after" | final code |
|---|---|---|
| parent menu with `fk_forearm.L`, pole, `root`, `spine_2`, `DEF-hand.L` active | 3 items, "Parent: Chest", HIPS works, hand 0.0007 mm | same: 3 items, "Parent: Chest", HIPS works, hand 0.0007 mm |
| spine bone active (`spine_2`) | arm panel shown; switch and parent work | same (all four operators poll true, switch_parent and switch_ikfk FINISHED) |
| Switch to IK while in IK | 0.0 mm | 0.0 mm, 0.0 deg |
| straight FK elbow, object turned 90 deg Z, scale 1.5 | 3.44 deg, verts 20.8 mm | 13.83 mm, 3.44 deg, verts 20.82 mm |
| after Symmetrize | operators refuse, nothing moves | refused (`poll() failed`), controls changed 0.0, 5 duplicate ids found as before |
| zero-driver file | switch_ikfk and switch_parent unavailable | same; both snaps work |
| operator-reported residual in the reviewer's cases | control residual (D10) | deform bones: e.g. FK twisted pose 0.01468 mm / 32.32 deg, half blend to IK 243.51 mm / 39.87 deg, straight elbow 13.83 mm / 3.44 deg |

### 3.5 Expressions

See `EXPRESSIONS.md`. Totals: 111 expressions, 99 simple, 4 restricted Python, 8 blocked; 20 of 20 driver-type/variable-type rows correct in both programs; programs agree on every row; all 6 rig drivers in the works set; driven values read from the evaluated constraints: weights [1,0,0], [0,1,0], [0,0,1] for parent 0, 1, 2; the three IKFK influences equal `ik` at 0, 0.5, 1.

### 3.6 Hops (`tests/t5_hops.py`, the reviewer's rule: parent link 0, constraint, IK chain, driver 1; driver reading a property counts 1 to a leaf)

| file | max | median | deform bones over 4 |
|---|---|---|---|
| `blend/arm_noscript_nospaces.blend` (no parent switch) | 3 | 2.0 | 0 of 8 |
| `blend/arm_noscript.blend` (with the three-space switch) | **4** | 3.0 | 0 of 8 |

The worst path ends in the Armature constraint on `ik_hand.L` and its target. The targets `spine_3` and `spine_1` are plain FK deform bones with no constraint, so the switch adds exactly one hop. The earlier review expected 5 when the target is a driven deform bone (a chest control copying another bone); here it stays 4 because the targets are not driven. With B-Bone handles counted the numbers are the same (4 and 3). Depth of Blender's own dependency graph was not measured.

### 3.7 Builder changes (`code/build_rig.py`, 83 lines added, 2 removed, each marked `# 7179:`; the copy of the original is `code/build_rig_unchanged.py`)

- F9 fix: the deform-weight layer of the copied mesh is removed before the bind (3 lines). Measured on the same spec: before 167 of 234 vertices carried 304 stale entries and a new vertex group started with 8 weighted vertices; after: 0 and 0 (`results/f9_*.json`).
- Enum custom properties (`enum` field of a property).
- The rig description (about 50 lines): reads a `description` block in each recipe (`recipes/arm.json`, `recipes/spine.json`) and the `description.body` of the spec; no bone name in the builder. A patch can change a control entry (`set_description`).
- A `--seed` argument.
- D9: the property value is also stored as the UI default (`default=` in `ui.update`, 2 places). Read back after the rebuild in both programs: `ik` default 1.0, `parent` default 0.
- The parent switch is a patch (`code/patches/hand_spaces.json`): `parent: null` on the hand, an Armature constraint with three targets, the enum property, three drivers. Drivers on any path were not needed: constraint paths with one variable were enough (`targets[k].weight`).
- Not changed: the mesh cut now lists the Rigify groups in `specs/arm_torso.json`.
- Unchanged builder on the same spec: builds the same 17 bones, 10 constraints, 3 drivers (sanity), then F9 shows the stale weights.

Also built: `blend/arm_noscript_zero.blend` (no drivers and no parent switch: three influences by hand, 66.8 kB), `blend/arm_noscript_nospaces.blend` (slider only).

What strained the "part is data" idea: the patch for the parent switch names `root`, `spine_3`, `spine_1` directly, so it belongs to this spec and is not reusable on another body. The description block repeats bone names (one more list next to the bone list). The pole angle is still found by a numeric search in the builder.

### 3.8 F5 forearm twist (optional, measured, not adopted)

Sweep (`tests/f5_twist_sweep.py`): the IK hand is turned in 15 degree steps from -150 to 150 about the forearm axis; elbow bend 65.9 degrees; one mesh vertex of a ring at mid-forearm is tracked around the axis. An even half twist gives about 7.3 per step. Step spread, reversals (steps below 0):

| wrist bend | delivered file | twist constraints read the Euler angle in order XZY |
|---|---|---|
| 40 deg about the elbow hinge | steps 5.4 to 9.8, 0 reversals | steps 7.3 to 7.4, 0 |
| 80 deg about the elbow hinge | 5.5 to 9.8, 0 | 7.3 to 7.4, 0 |
| 40 deg sideways | -4.3 to 36.4, 4 reversals | 6.5 to 7.6, 0 |
| 80 deg sideways | -75.8 to 74.3, 6 | -79.3 to 10.9, 2 (one jump of -79 and one of -72) |

The change is one setting on two constraints (`code/patches/twist_XZY.json`, `blend/f5/twist_XZY.blend`): no new bone or constraint. Other orders were tried once at a 40 degree hinge bend only (results not kept): YXZ and YZX smooth, ZYX had a 27 degree jump. The remaining 80 degree sideways failure shows that a swing-twist-safe recipe (Damped Track plus Copy Rotation, or bendy segments) would be needed to be complete. Not adopted into the delivered file so that the rest of the numbers stay tied to one file. Hops of the variant were not measured.

### 3.9 Not checked

- The enum property drawn as a dropdown in the Custom Properties panel, in either program (only the stored UI data was read back).
- The sidebar panel in a real window (draw logic only, with a recording layout); `code/launch_user.py` was only compiled, never run in a window (setting the Rig tab by script, view framing); the launcher `launch_user_window.ps1` only with `-DryRun` and the parser.
- Right arm, mirrored moves, other bodies and other rigs (the generic claim holds for one two-bone arm plus a spine).
- Blending between spaces: the parent property is an int, so weights between 0 and 1 were never produced on the rig. The expression `clamp(1 - abs(v - k))` was checked on 0.0, 0.5, 1.0, 2.0 in the census only.
- Chains with three IK bones. (The straight-limb pole branch was exercised by the reviewer: section 3.4.)
- Weight quality, shape at the elbow, speed or timings, older Blender versions, drivers with auto-run switched ON.
- Hop count measured with Blender's dependency graph.
- The Symmetrize case with the new patch in a window; a real second arm as its own part (only the Symmetrize copy was tried, by the reviewer and in the re-run).
- Anything in a window (the reviewer did not either): the dropdown, the panel, Ctrl+Z after the operators.
- A rebuild in place keeping animation (known from the earlier review: the builder makes a new object).

### 3.10 Files

- `BUILD_REPORT.md`, `EXPRESSIONS.md`, `TRY_ME.md` (the task is issue #7179)
- `blend/arm_noscript.blend` (delivered), `arm_noscript_zero.blend`, `arm_noscript_nospaces.blend`, `sanity_unchanged.blend` (unchanged builder), `f5/twist_XZY.blend`, `*.build.json` (build reports)
- `code/build_rig.py`, `code/build_rig_unchanged.py`, `code/recipes/arm.json`, `code/recipes/spine.json`, `code/patches/hand_spaces.json`, `code/patches/twist_XZY.json`, `specs/arm_torso.json`
- `code/bfa_rig_ops.py` (426 lines: operators, panel; carries the reviewer's `# REVIEW:` marks; the version before the review is not kept in the folder tree except `tmp/bfa_rig_ops_before_review.py`), `code/launch_user.py`
- `tests/r3_operators_idswapped_copy.py`, `tests/r6_symmetrize_idswapped_copy.py` (the reviewer's scripts with the ids swapped), `tests/t1_content.py`, `t2_states.py`, `t2_compare.py`, `t3_operators.py`, `t3b_panel.py`, `t4_expressions.py`, `t4b_rig_drivers.py`, `t4_table.py`, `t5_hops.py`, `f5_twist_sweep.py`, `f9_stale_weights.py`, `probe_tag.py`, `probe_groups.py` (small probes)
- `results/review_r3_*.json`, `results/review_r6_bfa.json`, `results/*.json` (t1, t2, t2_compare, t3, t3b, t4 as `expressions_*`, t4b, t5, f5, f9), `logs/*.log`, `logs/run_all.log`
- `run_all.sh` (build and every test, in order), `build_arm.sh`, `run_bfa.sh` (private settings and temp folders), `build_sanity.sh`
- `launch_user_window.ps1` (`-Plain`, `-File zero`, `-DryRun`); the untouched inputs (builder, recipes, earlier review) are the engine trial record in `../7168-rig-engine-trial/`
