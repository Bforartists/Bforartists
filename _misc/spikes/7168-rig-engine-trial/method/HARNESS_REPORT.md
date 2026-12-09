# Rig engine trial: measuring harness (task #7168)

Status: harness built on two development files, then frozen (see `method/superseded_harness_v1/FREEZE.txt`). Not run on any other split file.
Development files: `rigify__leg_single.blend`, `rigify__biped_light.blend`. Option 1 baseline files built here: `own_recipe/v1_first_build/own__leg_single.blend`, `own_recipe/v1_first_build/own__arm.blend`.

Machine for every timing: one desktop PC, other programs running. Timings are comparable within one run only. Blender used: Bforartists 5.4.0 Alpha (hash daac4b00d943), background mode, scripts not auto-executed. Plain Blender used for check F: 5.4.0 Alpha daily build, hash 4fbd8b2332fd.

## 1. What each measurement means

All of it is in `method/superseded_harness_v1/harness.py`. One entry point: rig file + config json -> result json. The code has no engine names and no bone-name rules (checked with a text search). What depends on the rig (armature name, controls to move, properties that switch a mode) comes from the config.

### A. Size
Counted on the configured armature: bones, deform bones, bendy bones (segments > 1), pose-bone constraints by type, drivers (total; simple = driver type is not "scripted" or Blender flags the expression as simple; python = scripted and not simple; invalid = Blender's `is_valid` is false after evaluation with scripts off), drivers carrying F-curve modifiers, variable types, custom properties on pose bones and bones, bone collections, widget objects (distinct custom-shape objects), text blocks in the whole file. Drivers on other datablocks (shape keys, materials) are listed separately.

### B. Dependency depth
Graph of bones. Edge X -> Y means "X depends on Y".
- Strict edges (the definition asked for): Y is the parent of X; Y is the target/subtarget or pole target/subtarget of a constraint on X (Armature constraint: any of its targets); Y owns a variable of a driver that sits on X (its pose bone, one of its constraints, or one of its properties), either as `bone_target` of a Transforms / Rotation Diff / Location Diff variable or as the bone named in a single-property data path.
- Full edges: strict plus (4) the bones above the tip of an IK chain depend on the IK target and pole too (Blender solves the chain as one operation), plus (5) custom bendy-bone handles.
- Third view `strict_property_reads_are_leaves`: strict, but a driver that reads a property of bone Y ends its chain at Y (it does not inherit Y's own parents and constraints). This is closer to how Blender orders the evaluation.
- Targets that are other objects, and references to the armature object without a bone, are not edges; they are counted as "external" (none in the four files).
- For each deform bone D: the longest path D -> ... -> root, counted in bones (D included; edges = bones - 1). Split into parent edges and non-parent edges along that path (a pair that is both a parent link and a constraint target counts as parent; ties prefer more non-parent edges). Reported: maximum, median over deform bones, histogram, one example path.
- `non_parent_edges_only`: the same computation on a graph with only constraint/driver (and for "full": IK-chain and bendy-handle) edges. This is "levels of constraint and driver dependency". Four levels deep means at most 4 edges = 5 bones on this view; the tables give edges.
- Cycles: strongly connected groups are reported (up to 10, 12 bones each) and contracted into one node for the path length. The run does not stop.

### C. Evaluation cost
- Controls and their amounts come from the config (rotation in degrees, location in metres, scale). Variants (e.g. IK mode, FK mode) are set through RNA paths in the config. Default is all controls listed.
- Before timing, a nudge test moves each control alone and counts deform bones that move more than 0.1 mm or 0.01 deg. A control with no effect is reported (`controls_without_effect`); a config error would show there. None in the final runs.
- Frame step: controls keyed at frame 1 (rest) and 21 (full amount), 30 warm-up steps, then 200 `scene.frame_set` calls cycling frames 1..20, each timed; median and 90th percentile. Only bones that depend on the keyed controls are re-evaluated, so the result depends on which controls the config keys.
- Drag step: one control (config `drag` index) switched between 0 and its amount, one `view_layer.update()` timed per switch, 200 steps, median. No animation on the rig for this test.
- Armature only: every object except the rig (and objects the rig's constraints/drivers point to) has `hide_viewport` set, so the depsgraph holds the armature only. With meshes: the meshes bound to the rig (parent or Armature modifier) are visible again. Modifiers stay as in the file (the leg mesh has a Subdivision Surface modifier). The sampled list of evaluated objects and a mesh check (largest evaluated vertex move between frame 1 and 21) are in the result, so a silent "mesh not evaluated" shows up.
- Reference: a plain chain of 20 bones, no constraints, no drivers, 20 keyed bones, own scene, built by the harness and timed before and after the rig in the same process. Ratio = rig median / mean of the two reference medians. A 200-bone plain chain is timed too, for scale.
- Garbage collector off while timing.

### D. No script in the file
- Every driver on the armature object and its data: read the driven value, change one input (custom property, or the pose of the target bone/object for Transforms/Rotation/Location Diff variables), update, read again, restore. Candidate property values: 1, 0, 2..9, 0.5, current +/- 1. Status: `responds`, `no_response` (no tried value changed the output: python expression not run, input clamped, or channel overridden), `untestable`.
- Text blocks are read, not run: Python `ast` of each block lists classes by kind (operator, panel, ...) with their `bl_idname` / `bl_label` / region/category as source text, plus `use_module`, `register`, driver-namespace and handler use.

### E. Pose survives save and load
Controls of each variant keyed at 0.5 and 1.0 of their amount (frames 1, 11). Deform-bone world matrices recorded at frames 1, 6, 11. File saved (copy), reopened, matrices recorded again; maximum difference reported in mm (translation), degrees (rotation, smaller of the two quaternion angles) and relative scale.

### F. Plain Blender
The same saved file is opened by a plain Blender binary (`--plain-blender`), matrices dumped by the harness in dump mode and compared with the values from the session that saved it.

### G. Rebuild (Rigify only, `method/superseded_harness_v1/rebuild_rigify.py`)
Steps, to repeat for other engines:
1. Enable the bundled add-on in the private user resources; find the metarig and its target rig.
2. Time `rigify.generate.generate_rig(context, metarig)` five times on the unchanged metarig.
3. Pose and key the controls of the first config variant on the generated rig (action), record deform matrices and evaluated mesh at frames 1, 11, 21.
4. Regenerate the unchanged metarig. Check: same rig object, action still assigned, F-curves resolve, property settings kept, deform matrices equal.
5. Lengthen one metarig bone by 10 % in Edit Mode (connected child follows), regenerate. Same checks, plus bone names, joint movement, vertex groups and weights.

## 2. Results

Single table, the two development files and the two light-recipe files. Timings: median of three runs of the frozen harness (ms; spread = lowest-highest run median). The IK/FK variants differ, so each file has an IK row and an FK row. Results per file are in `results/<file id>.json` (run 1, with the plain Blender check) and `__run2` / `__run3`.

### 2.1 Size (A)

| | Rigify leg_single | Rigify biped_light | Own leg | Own arm |
|---|---|---|---|---|
| bones | 49 | 222 | 16 | 10 |
| deform bones | 6 | 35 | 6 | 5 |
| bendy bones (segments > 1) | 4 | 22 | 0 | 0 |
| constraints | 50 | 209 | 6 | 3 |
| constraint types | Copy Transforms 19, Stretch To 6, Copy Scale 5, Copy Rotation 5, Damped Track 4, Copy Location 3, Limit Rotation 3, IK 2, Armature 2, Limit Distance 1 | Copy Transforms 87, Stretch To 29, Copy Scale 23, Damped Track 16, Copy Rotation 15, Copy Location 12, Armature 9, IK 8, Limit Rotation 6, Limit Distance 4 | Transformation 4, IK 1, Copy Rotation 1 | Copy Rotation 2, IK 1 |
| drivers | 19 (13 on object, 6 on armature data) | 113 (89 + 24) | 0 | 0 |
| ... simple / python / invalid with scripts off | 19 / 0 / 0 | 113 / 0 / 0 | - | - |
| ... with F-curve modifiers | 9 | 36 | - | - |
| custom properties on bones | 9 on 4 bones | 39 on 17 bones | 0 | 0 |
| bone collections | 18 | 18 | 3 | 3 |
| widget objects | 18 | 80 | 0 | 0 |
| text blocks in file | 1 (69 kB) | 2 | 0 | 0 |

Of the Rigify drivers, 16 (leg) and 64 (biped) are plain "sum of one variable"; the rest are scripted type but Blender flags them as simple expressions (e.g. `var == 1`), so no Python is needed.

### 2.2 Dependency depth (B), bones in the longest chain ending at a deform bone

| view | Rigify leg | Rigify biped | Own leg | Own arm |
|---|---|---|---|---|
| strict, all edges: max / median (bones) | 26 / 23.5 | 41 / 31 | 9 / 6 | 5 / 4 |
| ... longest path split: parent edges + non-parent edges | 18 + 7 | 29 + 11 | 5 + 3 | 3 + 1 |
| full, all edges: max / median | 27 / 24.5 | 42 / 32 | 11 / 10 | 6 / 5 |
| strict, non-parent edges only: max bones (edges) / median bones | 3 (2) / 2 | 3 (2) / 2 | 3 (2) / 1.5 | 3 (2) / 2 |
| full, non-parent edges only: max bones (edges) | 3 (2) | 3 (2) | 3 (2) | 3 (2) |
| strict, property reads are leaves: max / median | 25 / 22.5 | 42 / 32 | 9 / 6 | 5 / 4 |
| cycles (strict) | 0 | 1 | 0 | 0 |

- The biped cycle is the pair `MCH-torso.parent` and `torso`: the parent-switch driver on the first reads a property on the second, which is its child. It is a property read, not a transform loop; with "property reads are leaves" it disappears. 35 deform bones (all of them) have a chain through it in the strict view.
- Reading: by the "levels of constraint and driver dependency" view (parents ignored) every rig has at most 2 edges. By the "whole chain" view the Rigify legs run 26-27 bones and the biped 41-42, mostly parent links (18 + 7 on the leg path); the light recipe runs 5-11. Which of the two is "four levels deep" is the open definition; both are in the result.
- Example Rigify leg path (strict): deform toe, foot, shin.001, shin, thigh.001, thigh (all parent links), then tweak, MCH tweak, shin tweak, MCH tweak, ORG shin, MCH shin IK, IK target, parent switch MCH, ..., foot roll MCH chain, heel/spin/foot IK controls, parent MCH, parent control, root.

### 2.3 Evaluation cost (C), ms, median of three runs (range of run medians)

| file, variant | controls keyed | frame step, armature only | frame p90 | frame step, with meshes | drag step, armature only | drag step, with meshes |
|---|---|---|---|---|---|---|
| Rigify leg, IK | 6 | 0.127 (0.124-0.127) | 0.153 | 0.158 | 0.266 (0.253-0.267) | 0.304 |
| Rigify leg, FK | 4 | 0.117 (0.117-0.118) | 0.137 | 0.148 | 0.265 (0.261-0.272) | 0.303 |
| Rigify biped, IK | 22 | 0.348 (0.330-0.385) | 0.425 | 0.424 | 0.924 (0.892-0.961) | 1.043 |
| Rigify biped, FK | 21 | 0.348 (0.313-0.382) | 0.393 | 0.363 | 0.908 (0.798-0.922) | 0.984 |
| Own leg, IK | 5 | 0.193 (0.191-0.197) | 0.225 | 0.234 | 0.260 (0.259-0.289) | 0.290 |
| Own leg, FK | 4 | 0.028 (0.026-0.037) | 0.041 | 0.064 | 0.043 (0.034-0.058) | 0.081 |
| Own arm, IK | 3 | 0.278 (0.277-0.278) | 0.332 | 0.309 | 0.242 (0.229-0.275) | 0.301 |
| Own arm, FK | 3 | 0.026 (0.020-0.029) | 0.034 | 0.054 | 0.042 (0.027-0.043) | 0.065 |

Reference chains in the same runs (median of the three runs of the mean of before/after): 20 bones 0.046-0.060 ms frame step, 0.045-0.056 ms drag step; 200 bones about 0.43-0.48 ms frame step, 0.44-0.53 ms drag step.

Ratio to the 20-bone reference (frame step, armature only, per file the median of three runs): Rigify leg 2.5-2.7, biped 7.6, own leg IK 4.1 / FK 0.6, own arm IK 4.6 / FK 0.4. Against the 200-bone chain: Rigify leg 0.26-0.28, biped 0.80, own leg IK 0.42, own arm IK 0.58. Drag step against the 20-bone reference: Rigify leg 4.7, biped 20, own leg IK 4.8, own arm IK 5.0.

What the numbers say, and do not say:
- Every rig here evaluates in well under 1 ms per frame on this machine; a 222-bone Rigify biped costs about as much as a plain chain of 200 bones. At this size, speed does not separate the options.
- The own recipe in IK mode costs more than the Rigify leg (0.19 vs 0.13 ms) although it has a third of the bones. Cause found by experiment (frozen harness, own leg IK variant, three runs): the IK constraint with "Rotation" on (foot orientation follows the target) costs 0.19-0.20 ms; the same constraint without rotation costs 0.064-0.066 ms. An unreachable target costs more again (0.36 ms in a pre-freeze check). The IK constraint is the cost of the recipe, not the bone count. In FK mode the recipe costs less than the 20-bone chain.
- The 20-bone reference is near the noise floor of the timer: before/after medians in one run differ by 2-58 % (see `drift_between_before_and_after_percent` in each result), and in run 3 of the biped file the ratio doubled because the reference got faster, not the rig slower. Compare the absolute milliseconds across runs; use ratios only with that spread in mind.
- A drag step (one tagged update) costs about 2-3 times a frame step on the Rigify rigs, because the whole dependent graph is re-evaluated; on the recipe's IK rows they are close to equal.
- The with-meshes check: evaluated mesh moved 131-954 mm between frame 1 and 21, so the meshes are evaluated in the "with meshes" rows. The leg meshes have a Subdivision Surface modifier (as in the file); the own arm mesh is the left arm cut out of the biped mesh (127 vertices), the Rigify biped mesh is the whole body (666), so mesh rows are not comparable between the arm and the biped.

### 2.4 No script in the file (D)

| | Rigify leg | Rigify biped | Own leg | Own arm |
|---|---|---|---|---|
| drivers that respond to a changed input with scripts off | 19 of 19 | 113 of 113 | none exist | none exist |
| drivers not responding | 0 | 0 | - | - |
| UI script classes (read, not run) | 12 operators, 3 panels (in 1 text block) | the same in each of 2 text blocks (the second is a leftover copy) | no text | no text |

Features that exist only through the Rigify UI text block (operator labels read from the text): Snap Bones, Apply Snap To Keyframes, Clear Keyframes And Transformation, Snap IK->FK (+ bake), Snap IK->FK With Roll (+ bake, leg), Toggle Pole (+ bake), Switch Parent (Keep Transform) (+ bake), Get Frame Range; panels Rig Main Properties (the IK/FK, pole, follow and parent sliders), Rig Bake Settings, Rig Layers. So without the script the rig still evaluates and the properties can be changed in the Bone properties tab, but there is no snapping, no keep-transform parent switch, no bake and no layers panel. Class names and `bl_idname` are built from `rig_id` at run time, so the idnames in the result are source expressions.

### 2.5 Save and load (E) and plain Blender (F)

All four files, both variants: the deform-bone matrices after save and reload are identical to the session that saved them (0.0 mm, 0.0 deg, 0.0 relative scale), and identical in the plain Blender 5.4 daily build (0.0 / 0.0 / 0.0). The action survives reload. Limits: this compares one engine's file with itself and the plain build is the same Blender generation, so it cannot show differences between Blender versions or effects that only appear when scripts run.

### 2.6 Rebuild (G), Rigify only (`results/rebuild__rigify__*.json`)

| | leg_single | biped_light |
|---|---|---|
| regenerate time, 5 runs, median (range) | 30 ms (28-32) | 101 ms (99-109) |
| rig object kept (same object) | yes | yes |
| bone names identical after regenerate (also after edit) | yes | yes |
| action right after regenerate | **unassigned**: animation data exists, action has 0 users (it would be dropped on save) | same |
| drivers right after regenerate | rebuilt (13 on the object) | rebuilt (89) |
| property settings (e.g. pole on) | **reset to defaults** | reset |
| after re-assigning the action and re-applying the properties, unchanged metarig: deform matrices, mesh | 0.0 mm, 0.0 deg, mesh 0.0 mm | same |
| without re-applying the properties | deform bones off by up to 35.4 mm / 8.9 deg | 26.9 mm / 8.3 deg |
| metarig `thigh.L` lengthened 10 % (0.4252 -> 0.4677 m) | knee and ankle follow | same |
| F-curves that still resolve to a property (action re-assigned) | 21 of 21 | 76 of 76 |
| keyed control values at frame 21 vs keyed | 0.0 | 0.0 |
| deform joints moved by the edit | max 42.5 mm, 3 joints over 1 mm | same |
| posed deform bones, before vs after the edit | up to 51.5 mm / 4.8 deg | 48.7 mm / 3.9 deg |
| posed mesh vertices, before vs after the edit | up to 25.0 mm | 21.4 mm |
| vertex groups and weights | unchanged (by group name) | unchanged |

Findings:
- Rebuild keeps names, so keys still target the same controls, but it detaches the action and resets property settings. A rebuild flow has to re-assign the action and restore the properties itself, or the pose and the IK/FK state are lost.
- Weights are not touched. After moving a joint by 42 mm the mesh still bends around the old shape: the posed mesh differs by up to 25 mm. The user must re-bind or re-weight; Rigify does not.
- Test used `generate_rig`, the function behind the Generate button. The button's operator was not run.

## 3. Option 1 baseline: our own light recipe (`own_recipe/v1_first_build/`)

Files: `own__leg_single.blend`, `own__arm.blend`, built by `own_recipe/v1_first_build/build_own.py` (run on the Rigify split file of the subject; bones and constraints created from a short table of landmarks and rules, plain data). The leg is fitted to the deform bones of `rigify__leg_single` (hip, knee, ankle, ball, toe tip); the heel point comes from the Rigify metarig's heel bone (a landmark that is not a deform bone). The arm is fitted to the left arm of `rigify__biped_light` (shoulder, elbow, wrist, hand tip). Same mesh: the leg mesh is the Rigify leg mesh (138 vertices); the arm mesh is the 127 vertices of the biped mesh that belong to the left arm. Both bound with Blender's automatic weights to the deform bones only (not cleaned; weights not inspected).

Each file holds: the rig object, the mesh, three bone collections. No drivers, no custom properties, no text, no widgets, no actions. The file is 90 kB.

Bones: leg 16 (6 deform), arm 10 (5 deform).
- Result chain (animated directly, this is the FK chain): thigh, shin, foot, toe (arm: upper_arm, forearm, hand).
- Deform bones: upper half and lower half of each of the two long segments (the lower half is the twist bone), foot and toe deform directly. 6 for the leg, 5 for the arm.
- IK controls: `ik_foot` (leg, on the ground, parent of the foot-roll mechanism), `foot_roll`, `ik_pole`, `ik_target`; the arm has `ik_target` and `ik_pole`. `root` parent.
- Foot roll (leg): 3 pivot bones (heel, ball, toe tip) nested under `ik_foot`, each with one Transformation constraint reading the X rotation of `foot_roll`: heel -90..0 deg, ball 0..60 deg, tip 60..180 deg mapped to 0..120. Roll up lifts the heel, roll down rocks onto the heel. Checked numerically: roll +30 deg lifts the ankle from 85 to 149 mm; roll -30 deg lifts the toes to 119 mm.
- Twist: one extra deform bone per segment. Upper segment (thigh, upper arm): Copy Rotation of the next bone's Y rotation, local space, 50 %. Shin (leg): the foot bone points forward, so the axial twist is the foot's rotation about its own Z; one Transformation constraint maps Z rotation to Y at 50 %. Forearm: Copy Rotation of the hand's Y at 50 %. Checked: foot or hand turned 30 deg about the limb axis turns the lower half bone by 15.0 deg. Cost: the twist is a two-step, not a smooth gradient; each segment is two rigid bones.
- IK: one IK constraint on the last chain bone (foot, hand), chain of 3, tip at the bone's tail, rotation on, pole target, pole angle found by search so the rest pose is unchanged (rest error 0.0006 mm leg, 0.004 mm arm, both IK on and off).

IK/FK switch, what I chose and what it costs the animator: the same bones are both the FK controls and the result. The influence of the one IK constraint is the switch: 0 = FK (the animator rotates thigh, shin, foot), 1 = IK (the IK constraint overrides those rotations), values in between blend the solver result with the FK pose. No driver, no property, no second chain; 1 constraint, 0 extra bones. Cost to the animator:
- The influence sits on the bone's constraint (Bone Constraints tab), not on a slider; to switch over time the animator keys it there. A panel in an add-on could show it; the file itself has none.
- While IK is on, the thigh/shin/foot rotation channels are ignored, but still selectable; there is no stored FK pose to return to, so switching IK to FK pops to the old FK values, and FK to IK pops to wherever the IK control sits. Matching needs an operator (see below).
- Alternatives and their cost, not built: two full chains (FK and IK) with Copy Transforms on the result chain: about +8 bones and +8 constraints per limb, and 4 influence values to key per switch instead of 1; or a slider property with drivers (what the engines do): +1 property, +4..8 drivers per limb, which the stated goal excludes.

Measured with the harness (section 2): leg 16 bones / 6 constraints / 0 drivers against 49 / 50 / 19; arm 10 / 3 / 0. Depth: strict whole-chain 9 (leg) and 5 (arm); non-parent levels 2 edges. Cost: IK row 0.19-0.28 ms, FK row 0.03 ms.

Experiments with the recipe (not in the frozen results, single files in work scripts): IK iterations 100 gives the same reach (0.04 mm) and the same cost; 50 iterations misses a 150 mm reach by 48 mm; the default 500 stays. Built-in IK stretch (constraint option on, per-bone stretch 0.1 on thigh and shin): target 300 mm beyond reach is reached to within 0.2 mm, against 295 mm short without it.

### What the light recipe cannot do that the engines' limbs do, and what it would cost to add

Estimates marked "not built" are my counts from the recipe structure, not measured.

| missing | what the engines have | cost to add to the recipe (bones / constraints / drivers) |
|---|---|---|
| Stretch | IK stretch with a switch, stretchy FK | Tested for IK: 0 / 0 / 0 (constraint option + per-bone stretch value on 2 bones); always on while IK is on, scales the segments and the twist bones with them; a switch means keying a boolean on the constraint. FK stretch (scaling) is manual. |
| Bendy segments (smooth twist and bend) | bendy bones with 10 segments, tweak handles | Not built: set segments on the two long deform bones with handles to the next bone; replaces the 2 twist bones and their constraints (net -2 bones, -2 constraints), 0 drivers; adds bendy-handle dependency edges (counted in the "full" depth view). |
| Tweak / rubber-hose controls | 5 tweak controls per leg in Rigify | Not built: about +5 bones, +5 to +10 constraints per limb, 0 drivers |
| IK/FK snapping | operator in the UI script, bake variants | Needs an operator (script or native code): 0 / 0 / 0 in the rig. With the single chain the FK pose is not stored while IK is on, so the operator must compute it from the visual pose. A constraint-only version would need a ghost chain: about +4 bones +4 constraints per limb and still manual keying. |
| Parent switching (foot, pole, hand to root / body / world / chest) | Armature constraint weights driven by an integer property, keep-transform operator | Not built: 1 constraint per space per switched control (3 spaces on 3 controls = about 9), 0 bones, 0 drivers; the animator keys all influences by hand (no exclusivity without drivers) and the control jumps on switch unless an operator sets the inverse. |
| One slider for IK/FK, pole on/off, follow, stretch | custom properties on one control + drivers | Needs add-on panel or properties on a bone; no slider in the file by design. |
| Hide controls of the inactive mode | drivers on bone visibility | Not built: key bone-collection visibility together with the switch (2 keys), or an operator. 0 / 0 / 0. |
| Foot rock (side tilt) and heel spin | in the leg (rock and spin controls) | Not built: about +3 bones (2 pivots + 1 spin) and +2 constraints. |
| Widgets (control shapes) | 18 widget objects on the leg | +1 widget object per control, about 8 per limb; objects, not bones. |
| FK follow of the parent, limb-follow | constraint weight by property | 1 Copy Rotation per limb with a keyed influence, 0 bones. |
| Extra types (digitigrade, paw) | other templates | Not covered. |

Rest-pose check that must hold for any fitted recipe: the IK chain needs a bend. The two limbs here bend by 20 mm (leg) and 14 mm (arm) off the straight line; a perfectly straight limb has no pole direction and the builder stops with an error.

## 4. Known weaknesses of the harness

1. Timing floor. The rigs cost 0.03-0.4 ms per frame; the 20-bone reference costs 0.05 ms and drifts up to 58 % inside one run. Differences between engines of a few tenths of a millisecond are inside the noise of one run. Use three runs and the absolute milliseconds. The 200-bone chain is a steadier scale.
2. The frame step re-evaluates only what depends on the keyed controls. The result depends on which controls the config keys; configs for different engines must key the controls an animator would use in that mode. There is no "evaluate everything" timing in the frozen harness.
3. Background mode only: no viewport redraw, no GPU, no selection overlay. Threading settings of the machine matter.
4. Dependency graph: only edges inside one armature; other objects counted as external; shape-key, collection and object-level drivers are not edges; drivers that write to armature-data properties are attributed to the bone only if the data path names a bone; IK chains are treated as one solve (an assumption); an IK chain length of 0 (to root) is handled; Child Of, Armature and Action constraint targets are covered through the generic target fields, other exotic constraints only if they use `target`/`subtarget`.
5. Driver test: inputs are changed one at a time to preset values; a driver that needs two inputs to change together, or an expression like `var == 12`, can come out as "no_response" without being broken. It cannot test python drivers with scripts on (not allowed here); it only classifies them (`python_expression_needs_script`, `invalid_with_scripts_disabled`). Transforms variables are perturbed in the bone's local channels, which can miss world-space-only effects.
6. Text block scan is static; classes built at run time are not seen; idnames are source expressions.
7. E and F compare a file with itself and with the same Blender generation; both gave exact zero, so they only guard against gross errors (lost action, lost bones, differences caused by this build).
8. The control config is hand-written. A wrong control (no deform effect) is reported, but a poor choice (a control nobody animates) is not.
9. Rebuild test is Rigify-specific and used the generate function, not the button. Rigify's version here is bundled 0.6.10.
10. One mesh is checked for evaluation; weights quality is not measured in any file.
11. `controls_effect` threshold (0.1 mm or 0.01 deg) is arbitrary.

## 5. Instructions for the next phase (other engines)

Do not edit `method/superseded_harness_v1/harness.py`, `method/superseded_harness_v1/run.sh`. Check `method/superseded_harness_v1/FREEZE.txt` hashes first. Add only a config per file.

1. Find the armature name in `split/manifest.json` (the object named `RIG ...`, `ARP RIG ...`, `CLOUD RIG ...`, `RC RIG ...`, `MX RIG ...`).
2. Write `method/superseded_harness_v1/configs/<file id>.json`:
   ```
   {"id": "<file id>", "armature": "<armature object name>", "meshes": null, "n_controls": null,
    "variants": [
      {"name": "ik", "drag": 0,
       "set": [{"path": "pose.bones[\"<bone>\"][\"<property>\"]", "value": 1.0}],
       "controls": [
         {"bone": "<control>", "channel": "rotation", "axis": "X", "amount": 25},
         {"bone": "<control>", "channel": "location", "axis": "Z", "amount": 0.1}]}
    ]}
   ```
   - `variants`: one per mode (IK, FK). `set`: RNA paths from the armature object, set before the variant and restored after; custom properties (`["name"]`) and plain attributes (`.influence`) both work. Use it to switch a mode or to enable a pole.
   - `controls`: bone name, `channel` rotation (degrees) / location (metres) / scale (added to 1), axis X/Y/Z, `amount`. Rotation about local X is a bend for most rigs; check the result.
   - `drag`: index of the control used for the drag-step test. `meshes`: null finds meshes parented to the armature or with an Armature modifier on it; give names if the mesh is bound another way. `n_controls`: use only the first N controls of every variant.
   - Choose the controls an animator would use in that mode; amounts must be reachable (an IK target pulled beyond reach costs more and distorts timing: this happened once during development).
   - After a run, check `C_cost.variants[*].controls_without_effect` is empty, `mesh_check.max_vertex_move_between_frame_1_and_21_mm` is above 0, and the reference drift fields are small.
3. Run, three times, interleaving files and engines (so machine load spreads evenly):
   ```
   set BLENDER_USER_RESOURCES to a fresh folder in your work folder
   method/superseded_harness_v1/run.sh <split file> method/superseded_harness_v1/configs/<id>.json results/<id>.json --work <folder> --plain-blender <plain blender exe>
   ```
   `run.sh` calls `bforartists.exe -b --factory-startup <file> --python-exit-code 1 --python harness.py -- <config> <out> [...]`. Extra arguments: `--only A,B,C,D,E,F` (subset), `--keep-files`. Environment: `BLENDER_EXE` overrides the Bforartists path. Save run 2 and 3 as `<id>__run2.json`, `<id>__run3.json` (no plain Blender needed after run 1). A run takes 5-10 s.
4. Add-on rigs: the file keeps the rig's own text blocks and drivers; scripts are not run (no `--enable-autoexec`). A python driver shows up as `python_expression_needs_script` / `invalid_with_scripts_disabled` in A and as `no_response` in D.
5. Rebuild per engine: copy `method/superseded_harness_v1/rebuild_rigify.py` and replace the generate call (steps 1-5 above). Report: time of regeneration, whether the object and names are kept, whether the action and property settings are kept (look right after regeneration, before touching anything), F-curves that still resolve, matrices after re-assigning, effect of a 10 % bone-length edit, weights.
6. Report the numbers as in section 2: the B table with strict, full and property-leaf views and the non-parent chain in edges.

## 6. Files

- `method/superseded_harness_v1/harness.py` (frozen), `method/superseded_harness_v1/run.sh`, `method/superseded_harness_v1/rebuild_rigify.py`, `method/superseded_harness_v1/FREEZE.txt`, `method/superseded_harness_v1/configs/{rigify__leg_single,rigify__biped_light,own__leg_single,own__arm}.json`
- `results/<file id>.json` (+ `__run2`, `__run3`), `results/rebuild__rigify__leg_single.json`, `results/rebuild__rigify__biped_light.json`
- `own_recipe/v1_first_build/build_own.py`, `own_recipe/v1_first_build/own__leg_single.blend`, `own_recipe/v1_first_build/own__arm.blend`
- `work/` scratch scripts (probes, experiments), can be deleted.
