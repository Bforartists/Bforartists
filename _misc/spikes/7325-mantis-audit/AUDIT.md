# #7325: Mantis Rigging Nodes as an open builder behind rig parts

Programs: Bforartists 5.3.0 (Blender 5.4.0 Alpha core, build of 14 December) and plain Blender 5.4.0 Alpha (daily 4fbd8b2332fd). Mantis 0.13.4, commit 9fb13d31af694c589306eae08f3ee66208d348bd (5 November 2026), fetched by one `git clone`, GPL-3.0-or-later. Headless runs: `-b -Y --factory-startup --offline-mode`. Live windows: `--factory-startup --enable-event-simulate --offline-mode`, OpenGL and Vulkan. Every run used its own settings and temp folders, and Mantis was loaded from a private extension folder in this process only.
Paths are relative to the work folder. Numbers come from `results/`, logs from `logs/`, scripts from `code/` and `live/`. "Read" = from the source, "measured" = a run, "not checked" = not done.

## 1. Overview

Mantis describes a rig as a node graph and builds an ordinary Blender armature from it. It is pure Python (45 files, 23,633 lines, no tests), registers and runs on both 5.4 cores, and needed two small patches (`patches/`): one to build a bone from a plain vector input, one to export a graph to JSON. A two-bone IK/FK arm, written as a graph of 72 nodes whose inputs are four joint positions and a side, builds in 11 to 15 ms and gives 10 bones, 7 constraints and 3 drivers. Saved, with the add-on switched off and the file reopened in Bforartists and in plain Blender with auto-run off, the rig poses with a largest difference of 0 in six poses; the file has no text block, no handler and no driver that needs Python. The kit's drop, Adjust and Apply could be wired to it with a 239-line module and three hook lines, and ran live on both graphics backends. What does not fit: Mantis rebuilds a whole armature (it removes every bone, constraint, driver and bone collection of the armature it executes into), so a part cannot be added to a character that already holds other parts; it cannot write the rig description tags where the kit reads them; and a bone node is 1,434 px tall, so a graph of a whole rig is not readable at a glance. **Stated plainly (added after review): with today's Mantis a graph builds a whole armature, so the unit is one graph per character, not a part placed next to recipe parts.** Recommended: an optional bridge, not shipped with Bforartists (BRIDGE.md section 6). The review (section 4 below) widened the "no add-on afterwards" result and found three defects in the bridge, all fixed in the bridge copy.

## 2. Mid level, in plain words

🔌 **Does it run?** Yes, on both cores, as a normal extension from a local folder. It enables in 0.6 s, adds 113 node types, 101 socket types, two tree types (`MantisTree`, `SchemaTree`) and 29 operators. It did not need the network. Its bundled wheel (a small graph-layout library) is extracted by Blender into the private folder and is only used for the "tidy nodes" command.

🩹 **What had to be patched.**
1. A bone built from a Vector input node failed (`bpy_prop_array - Vector`); a vector that comes from a math node works. One line (`patches/0001_vector_input_as_tail.diff`).
2. Exporting a graph to `.rig` JSON failed on this core: `NodeTree` has a new bytes property `deep_hash` that the exporter tries to write (`patches/0002_json_export_deep_hash.diff`, one entry in an ignore list).
Also seen, not patched (corrected): a Python `SyntaxWarning` (an invalid escape in a regular expression) when the module is compiled for the first time; it does not print once the bytecode is cached.

🧱 **How a rig is described.** Nodes for inputs, vector and matrix maths, bones, constraints, drivers, custom properties and bone collections, joined by links. The arm: four joint inputs and a side string; maths that find the bend plane and the sideways direction of the elbow; three matrix nodes per bone (place the head, point the tail, turn the roll); ten bone nodes with their parent links and constraint chains; one custom property `ik`; one switch node that turns that property into a driver; one armature node. Reading it left to right works; reading a bone node does not (see below).

⚙️ **What a build makes.** An armature object, bones, constraints, drivers, custom properties on pose bones, bone collections. For the arm: 10 bones (3 deform), 6 Copy Transforms and 1 IK, 3 scripted drivers with the expression `a`, 1 property, 4 bone collections. The IK pole angle is found by Mantis itself (a search), so no pole angle has to be written.

🔁 **A rebuild (corrected list).** Kept: the armature object, bone names, the action, NLA track and strip, the keyed `ik` property, bone colour, lock flags, rotation mode, armature-data properties, the mesh's vertex groups and Armature modifier, the object's parent. Lost on every run: extra bones and their keys, user constraints and drivers, object and pose-bone properties, bone-collection properties and user collections, custom shape and scale, B-Bone segments (4 to 1), envelope distance (0.3 to 0, the kit sets it after a drop), the bone hide flag, the selection; anything the kit added (its hold bone). An object parented to a bone follows the bone's new rest place. A rebuild also makes the armature the selected, active object even when you were working on something else.

📦 **After the build, without the add-on.** The rig poses exactly as before (largest difference 0 in six poses, both programs). The review (independent) widened it: also with Stretch To, a Damped Track inside a node group, a two-variable scripted driver, an Average driver, Spline IK on a curve and a schema loop of 4, over 7 keyed frames and 4 ways of reopening (with and without the tree, Bforartists and plain Blender, auto-run off): largest difference 0. Nothing is left running in the file. The graph stays in the file as a node tree; without the add-on it loads as an "undefined" tree with its 72 nodes and costs about 0.9 MB. It can be deleted before saving.

🧹 **Switching the add-on off is not clean.** Its unregister leaves its 10 handlers in place (they keep pointing at the old module) and, with a Mantis tree in the file, 45 tracebacks were printed during the switch-off (a typo in the unregister code: the tree types are compared as one string).

📏 **Rules of the track (corrected).** No script in the file: yes. Driver expressions the simple evaluator accepts: 3 of 3, for this arm only (Mantis's Driver node takes any typed expression, so a graph can write a driver that needs Python; the hook deformer and the switch write simple ones). Depth: for the arm graph the 7179 hop census gives 2 (constraint and driver hops with parents free; it is not a hierarchy depth); Mantis enforces no limit: a schema loop of 4 made a 4-bone parent chain in the review's graph. The 576-node graph is eight copies of the arm and says nothing more about depth.

⚠️ **Rough edges for a part builder.** Live re-run needs a node editor (the depsgraph handler reads the editor's space); from a timer or the 3D View it does not run by itself, a direct call does. The custom property outputs of a node are created by the editor's redraw code, so a graph built by script must add them by hand. The JSON export contains Python-version keys and a per-process hash.

## 3. Technical

### 3.1 State on the core (A)

| item | value |
|---|---|
| source | 45 Python files, 23,633 lines (largest: `socket_definitions.py` 3,056, `misc_nodes.py` 2,026, `utilities/utilities.py` 1,609, `base_definitions.py` 1,553, `utilities/i_o.py` 1,403) |
| tests | none in the repository (no test folder, no example `.rig` or `.blend`, no component pack) |
| history | 751 commits; 160 since 1 June 2026 (by month: 2026-05 1, 08 10, 09 19, 10 120, 11 11); last commit 5 November 2026 |
| declared support | Blender 4.2.0 and later; extension manifest; wheel `grandalf` 0.8 (pure Python) |
| registers on Bforartists 5.3.0 and plain Blender 5.4.0 Alpha | yes, both: 0.63 s and 0.65 s to enable; 113 node classes, 101 socket types, 29 `mantis.*` operators (`results` none, `logs/a_bfa.txt`, `logs/a_blender.txt`) |
| handlers it adds | depsgraph_update_pre, depsgraph_update_post, load_post x4 (selection sync timer, autoload components, version update, reroute cache), animation_playback_pre and _post, undo_post, exit_pre; a timer at 0.01 s (selection sync) |
| code quality | readable, heavily commented, large per-node classes, many TODO and HACK notes; mixes UI and execution code; relies on `bpy.ops.object.mode_set`/`select_all` during execution and on `bpy.context.space_data` in handlers and export |
| what a weekly merge could break | anything in RNA it names: `NodeTree` properties (the first break found, `deep_hash`), `Bone`/`PoseBone`/constraint properties, node socket API (it has version branches for 4.4, 4.5 and 5.0 in `versioning.py`, 663 lines), Python version (the export carries 3.13 class attributes). Core UI changes matter little: it adds no panels to the 3D View (corrected: it does append to the 3D View's Add > Armature menu, the node editor's Add and context menus and File > Import) |

**Source read before the first run (section 2 of the brief).** `rg`-style search of all 45 files for network, subprocess, shell, `exec`/`eval`, file writes and wheel code: no network or subprocess call anywhere; no `exec`/`eval`; the only file reads are `.rig` JSON (component library, autoload folder, user import) and widget library folders in the add-on's own folder or the folders the user sets; the only file write is the user's own JSON export (`write_json_data`). `autoload_components` runs at every file load and scans its folder (the folder does not exist in the repository). Wheels are handled by Blender's extension mechanism, not by Mantis. At run time the process had `bpy.app.online_access` False (asserted by `code/mantis_boot.py`). Nothing reached outside the work folder: settings, temp and the extracted wheel all sit in the private settings folder.

### 3.2 The graph (B)

- **Tree types**: `MantisTree` (rigs), `SchemaTree` (loops and variable counts; read, not run). Node groups: `MantisNodeGroup`, `MantisSchemaGroup` (read, not run).
- **Menu categories (12)**: Input, Link (Transform), Link (Tracking), Link (Inheritance), Deformer, Transform, Driver, Geometry, Utility, Matrix, Groups, Group In/Out.
- **The arm graph** (`code/arm_graph.py`, 202 lines, 72 nodes, 117 links): 5 input nodes (4 vectors, 1 string); 16 vector-math nodes (subtract, cross, normalize, length, dot, scale, add, linear interpolation, multiply); 11 matrix nodes (4 set location, 4 set tail, 3 align roll, for upper arm, forearm, hand and the pole); 10 string-join nodes (bone name plus side); 10 Inherit nodes (parent links); 10 Bone nodes; 6 Copy Transforms, 1 IK; 1 Custom Property, 1 Switch, 1 Armature. Walk: `In_Shoulder/Elbow/Wrist/Tip` give points. `dUpper`, `dFore` give the two limb vectors; `BendPlaneNormal` is their cross product; `BendVector` is the elbow minus the middle of shoulder and wrist, with its part along the limb removed (`BendSideways`); `PoleOffset` scales it by the upper arm length and `PolePos` adds it to the elbow. Each bone gets a matrix from `Set Matrix Location` (head), `Set Bone Matrix Tail` (tail) and `Align Matrix Roll` (roll so that the bone's X axis is the elbow hinge). Each bone node takes a name, the matrix, a parent/constraint chain and a bone collection. The IK chain bone gets an IK constraint with the control and the pole as targets; each deform bone copies the FK bone, then the IK bone with an influence driven by the `ik` property.
- **Sizes in the editor** (measured, `results/live/g1_opengl.json`): a vector or math node 140 x 48..114 px, a constraint node 246..268 px, **a Bone node 1,434 px (1,456 for the one with a custom property)**. Ten bone nodes stack to about 14,000 px. Screenshots `screens/g1_opengl_01..08`, `g1_vulkan_*`, `g1blender_opengl_*`: the whole graph is a thin strip of bone nodes at the right; the zoomed views of inputs and maths are readable.
- **Comments**: Mantis has labels; I found no comment node or frame use in the code; the node `label` and `name` carry the meaning (`code/arm_graph.py` names every node).
- **JSON (`.rig`) export** (needs a node editor context: `export_to_json` calls `update_tree` with the editor; patch 0002 on this core): 467,380 bytes and 11,964 lines for 72 nodes and 117 links; two exports in one session are byte-identical; one changed joint value changes 4 lines; node order is the creation order. It also writes Python-version keys (`__firstlineno__`, `__static_attributes__`, present for the tree and for each node) and the tree's `hash_recursive` (a Python `hash()` of strings, read: not stable across processes; not compared across two sessions). Import with editor context: 0.16 s, 72 nodes and 117 links back, executes to the same 10 bones, 3 drivers, `ik` 1.0, forearm head equal to the exported value (`results/live/g1_opengl.json`, key `json`). For comparison the kit's arm recipe is 8,699 bytes and 436 lines for 14 bones, 10 constraints, 3 drivers.

### 3.3 The build (C)

Method: `code/t_c_measure.py`, both programs, headless, `update_tree(None, force=True)` then `execute_tree` (`update_tree` with a context needs the node editor). Times are wall clock of the call.

| measurement | Bforartists | plain Blender |
|---|---|---|
| small graph (72 nodes), parse + execute, runs 2 to 5 | 4.3..5.2 + 5.0..5.3 ms (first run 8.8 + 7.3) | 4.8..5.0 + 5.4..8.6 ms |
| live re-run after one input change, mean of 10 | 10.5 ms | 10.6 ms |
| large graph (8 arms in one tree, 576 nodes, 936 links, 80 bones) | 39..87 + 42..46 ms | 40..41 + 41..43 ms |
| one input of the large graph changed | 41 + 43 ms (everything re-runs) | 40 + 41 ms |
| no change, update + execute | 5.9 ms | 6.0 ms |
| in a node editor, operator `mantis.execute_node_tree` | 9.6..18 ms (OpenGL and Vulkan) | similar (`g1blender`) |

What a build produced: see section 2 (10 bones, 3 deform, 6 Copy Transforms, 1 IK, 3 scripted drivers, `ik` on the pose bone `ik_hand.L`, 4 collections, no text block, no custom shape). Pole angle -90 degrees, rest error of the IK chain below 0.001 mm. Not produced by this graph and not run: deformer nodes (armature deform, morph, lattice), custom shapes (widget input), weights. Mantis has nodes for them; the kit's own code made the weights.

Rebuild test (`rebuild` in `results/c_measure_*.json`, same in both programs): same armature object; bone names identical; the action with 3 curves on `fk_forearm.L` still there and the pose at frames 1 and 10 equal to before; vertex groups and Armature modifier of a mesh untouched; the user's object parent kept. Lost: a Limit Rotation constraint added by hand, a pose-bone custom property, an object custom property, a custom shape scale (reset to 1). Selection: with another object selected and active, after the rebuild the selection is the armature and it is active (changed). Scene object list, frame and mode unchanged. User-added bones are removed by design (read: all edit bones are deleted before the bones are made; not tested).

### 3.4 Our rules on its output (D)

Method: `code/t_d_poses.py` (make with the add-on on, check in processes that never load it), `code/cmp_poses.py`, the hop census `../7179_arm_noscript/tests/t5_hops.py` run unchanged. File: arm + a cone mesh skinned by automatic weights (48 vertices). Six poses (`rest`, `ik_move`, `ik_rot_pole`, `fk_bend`, `blend_half` with `ik` 0.5, `ik_far`), evaluated pose-bone matrices of all 10 bones.

| comparison | largest matrix element difference |
|---|---|
| add-on on versus add-on disabled in the same process | 0 |
| file with the tree, Bforartists `--factory-startup` -Y | 0 |
| file without the tree, Bforartists | 0 |
| file with the tree, plain Blender -Y | 0 |
| file without the tree, plain Blender -Y | 0 |

Content of the reopened file: texts 0, handlers only the program's own (Bforartists 3 load_post, 1 undo_post; plain Blender 2 and 0), `autoexec_fail` False, no add-on enabled, no Mantis module imported. The tree reads as type `NodeTreeUndefined` with 72 nodes; no warning printed on load besides the known "written by newer binary" line in plain Blender. Drivers: 3 of 3 `SCRIPTED` with expression `a`, `is_simple_expression` True, `is_valid` True in both programs (the census method of `../7179_arm_noscript/EXPRESSIONS.md`: a single variable is the simple case there; `a` itself is not in that census table, which uses `v`, so the flag was read from Blender). Depth: constraints 7, hops max 2, median 2, 0 of 3 deform bones over 4 (same with B-Bone handles counted).
Disable test: with the tree in the file, switching Mantis off printed 45 tracebacks (`'NodeTree' object has no attribute 'is_quitting'`), the 10 handlers stayed registered and the module stayed imported (`inspect_off_same_process` in `blend/d_make_bfa.json`).

### 3.5 Not checked

- Groups, schema (loops, variable counts), the meta-rig input node, deformer nodes, curve nodes: read, not run.
- Hand-made edits in the node editor with the mouse; undo inside the editor; the editor's live re-run by itself while the 3D View is active (a timer-driven value change did not re-run the graph; a direct call did).
- Component packs, example files, the author's beta: none were provided in `incoming/`.
- Linux and macOS; Blender 4.2 to 5.3; Mantis on other Python versions.
- Maintenance beyond reading the history.
- (Corrected) Licence: the distributed program is GPL-3.0-or-later (`release/license/license.md`) and 41 extension manifests under `scripts/addons_core/` already declare GPL-3.0-or-later, so shipping Mantis is the same kind of combination; the open question is maintenance. Not legal advice.

## 4. After review

The independent review (`review/REVIEW.md`) verdict: ready for hands-on with warnings. Defects and their state:

| # | defect | state |
|---|---|---|
| D1 | Apply with "Skin the mesh" re-skinned the kit's hold bone as an arm bone (the untraced mesh-follow difference: 64 foot vertices with 7 to 11 % arm weight; far vertices moved up to 41 mm, FK probe 87.5 mm) | fixed in the bridge; after: 9 far vertices, max 6.9 mm (recipe 9, 8.5 mm); FK 2, 3.9 mm (recipe 2, 3.5 mm); both backends, real mouse drag |
| D2 | a recipe part added to a graph armature was deleted silently by the next Apply (13 bones, keys, 5 vertex groups) | fixed: refused at the drop and at Apply, with a message |
| D3 | a graph build executes into any existing object of the same name (3 of 3 bones lost in a stand-in) | fixed: free name ("... Rig.001"); checked headless on both cores |
| D4 | Mantis: a run that fails half way is not rolled back (an exactly straight arm left 7 of 10 bones) | open, Mantis (ask 9) |
| D5 | Mantis: switching it on with a tree in the open file gives 45 tracebacks and the tree cannot run until the file is reopened | open, Mantis (ask 10) |
| D6 | Mantis: node group and schema nodes made by script print an init traceback, then work | open, Mantis |
| D7 | Builder menu shown without Mantis; tooltip carried an issue tag | fixed: shown only when Mantis is loaded, plain tooltip |

Claims corrected in these records: the mesh-follow cause (our weights, not Mantis); "depth 2" (hop census on the self-made arm only; no limit in Mantis); "8 hook lines" (17 lines in 5 files plus the modules); the speed cell (not like-for-like); what a rebuild loses (full list above); drivers (per graph); the Add > Armature menu entry; the licence wording; ask 1 (`update_tree(None)` already works; the blockers are the editor-made sockets and the file-load caches); three asks added (rollback on failure, caches when switched on with trees open, the `files` permission). The review also measured: a second graph naming the same armature leaves 0 of 10 bones of the first; a bone under a "Get Bone" of another armature does not parse; Adjust Rig + drag + Esc changes nothing; Ctrl+Z after Apply restores the elbow, a second removes the build.
Re-run after the fix: the headless bridge build and rebuild, the snap numbers (0.0212 mm and 0.0004 mm, unchanged), the three guards, and the live bridge on both backends with a real drag. Not re-run: the JSON round trip, the 576-node timings, the disable test.

## 5. Fit (F)

See `BRIDGE.md` section 6 for the table, the three options, the recommendation and the asks.

