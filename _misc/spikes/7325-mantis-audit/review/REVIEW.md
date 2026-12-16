# Review of #7325: Mantis Rigging Nodes audit and the bridge spike

Paths are relative to this review folder (`results/`, `logs/`, `screens/`, `code/`, `live/`), or to the audit folder above it (`../AUDIT.md`).
"Measured" = a run of the review's own scripts. "Read" = from the source. "Not checked" = not done.
Programs: Bforartists 5.3.0 (5.4.0 Alpha core, build of 14 December) and plain Blender 5.4.0 Alpha daily. Mantis was run only from the audit
folder's patched copy, only in processes started for this review, with private settings and temp folders inside this folder and `--offline-mode`.
Live windows: simulated events, OpenGL and Vulkan, each window quit by itself. No file outside this folder changed (file list compared before and after).

## 1. Verdict

**Ready for the maintainer's hands-on, with warnings.** The claim that matters most holds and holds wider than the builder showed: rigs built by
Mantis pose identically without the add-on in both programs, also for node kinds the builder did not use (Stretch To, a Damped Track inside a node
group, a two-variable scripted driver, an Average driver, Spline IK on a curve, a schema loop of 4), over 7 keyed frames: largest difference 0.
The "whole armature" claim also holds (read and measured). The bridge has three defects the builder's tests did not reach, all in our code, not in
Mantis: (1) Apply with "Skin the mesh" on re-skins the kit's hold bone as part of the arm, which is the untraced mesh-follow difference (64 vertices
of the feet carry 7 to 11 % arm weight; far vertices move up to 41 mm under the IK probe and 87.5 mm under the FK probe); (2) a recipe part added to
an armature that holds a graph part is deleted without a word by the next Apply of the graph part (a right arm of 13 bones vanished, its keys and
5 vertex groups orphaned); (3) a graph build executes into any existing object that has the new rig's name. All three are patched in a copy
(`code_patched/`), with measurements before and after. The hands-on window in `../TRY_ME.md` still loads the unpatched bridge, so step 3 there
(drag the elbow, Apply) shows defect (1). The recommendation (optional bridge, kept narrow) holds, with conditions (section 3, C6).

## 2. Holds (builder's claim, builder's number, review's number)

| claim | builder | review (method, file) |
|---|---|---|
| clone equals the recorded commit, patches minimal | 9fb13d31, 2 one-line patches | measured: `git status` clean, HEAD 9fb13d31; `mantis_patched` differs from the clone by exactly the 2 lines of `../patches/`; both lines are correct for their stated cause (read) |
| no network, subprocess, exec/eval; only the user's JSON export writes a file; wheel handled by Blender | read | read again (all 45 files): same result. The wheel was extracted into this review's private settings folder (`userres_bfa/extensions/.local/...`), measured |
| registers and runs on both cores | yes | measured: both cores headless; Bforartists live on OpenGL and Vulkan |
| poses identical without the add-on (arm) | 0 in 6 poses | measured: 0 over 7 keyed frames (1 to 20), 4 reopen checks (with and without the tree, Bforartists and plain Blender, auto-run off). The rig really moves: 179 mm (arm), 300 mm (own graph), 220 mm (skinned mesh) (`results/g2_compare.json`) |
| nothing left that needs Mantis | no text, no handler, undefined tree | measured: same; no Mantis custom property on objects or armature data; trees load as `NodeTreeUndefined` with their nodes and fake users |
| arm drivers simple | 3 of 3 `a` | measured: 3 of 3 simple and valid in both programs |
| rebuild keeps names, action, vertex groups, Armature modifier, parent | yes | measured, and also kept: NLA track and strip, the keyed `ik` property, bone colour, lock flags, rotation mode, armature-data properties (`results/rebuild_bfa.json`, `results/rebuild_blender.json`, identical) |
| rebuild loses hand-added constraints, properties, shape scale; steals selection | yes | measured, see C5 for the full list |
| Mantis rebuilds the whole armature it names | read | read (`xForm_nodes.py`, armature node: all edit bones, pose constraints, drivers of object and data, bone collections and object properties removed) and measured: a second graph naming the same armature left 0 of 10 bones of the first; a bone under a "Get Bone" of another armature does not parse (`KeyError: 'Relationship'`), nothing is added |
| bridge: drop, offer, Adjust, Apply, pose, both backends | Apply after a function call moved the elbow 35 mm | measured with a **real simulated mouse drag** of the elbow handle (press on the handle, 10 moves, release): handle grabbed (1 invoke), moved 126.4 mm (snapped to the middle of the arm), Apply: elbow 0.0 mm from the handle, same names, same ids, hold bone back, 3 drivers, 3 of 3 keys resolve; OpenGL and Vulkan identical (`results/live/rg_*.json`, `screens/rg_*_03_elbow_dragged.png`, `_04_applied.png`) |
| a graph part cannot join a rig that already holds parts | spike refusal | measured live: Arm (Graph) on the right forearm next to a graph arm, and Arm (Graph) on a body with a kit spine: both refused with the message "graph builder: Mantis rebuilds a whole armature..." (status bar and report popup), the first part unchanged (`screens/rs_opengl_03_after_graph_arm.png`) |
| rebuild time | 14 ms | measured 12.6 ms (Bforartists), 31 ms (plain Blender), one run each, headless |

Also measured, not claimed by the builder: Adjust Rig + a real drag + Esc changes nothing; Ctrl+Z after Apply restores the elbow (z 1.40982 again),
a second Ctrl+Z removes the build (rig, tree and Armature modifier gone), a third does nothing, Ctrl+Shift+Z brings the rig back; no crash in
15 live windows (`results/live/rg_opengl.json`, key `undo`; two of the 15 stopped on a fault of the test itself: a missing file argument, and
one simulated shelf drag on Vulkan that did not start; both were run again).

## 3. Changes (claims that are wrong, overstated or unproven)

- **C1. "Hierarchy depth: longest chain 2 (rule: at most 4)"** (`../AUDIT.md` section 2, "Rules of the track"). The census used counts
  constraint and driver hops with parents free; it is not a hierarchy depth, and it is the builder's arm only. Measured on the review's graph:
  hops 1; the schema loop of 4 made a parent chain 4 bones long (`results/hops_MixRig.json`, `results/parents_MixRig.json`). Mantis enforces
  no limit: a schema count N gives N parent levels, constraint chains are what the author wires. The sentence should name the arm graph and the
  hop rule. No example rigs exist, so the 576-node graph (8 copies of the arm) says nothing about depth beyond the arm.
- **C2. "The larger far movement of the graph rig ... was not traced"** (`../BRIDGE.md` section 3). Traced: it is the weights, written by our
  bridge, not Mantis's bones. Weight swap between the two rigs saved after the same drop, drag and Apply: the graph rig with the recipe rig's
  weights gives 9 far vertices moved (max 6.8 mm), the recipe rig with the graph rig's weights 73 (max 38.1 mm) (`results/tw_*.json`). The extra
  weights sit on 64 vertices with z below 0.23 m (feet and shins, 1.2 to 1.45 m from the arm). They are not there after the build (measured
  live, both builders: 0 such vertices, `results/live/rw_opengl.json`) and a rebuild without re-skinning leaves the weights unchanged (208 vertices
  with arm weight before and after, `results/apply_weights_*.json`). Cause (read, confirmed by the patch): Adjust turns "Skin the mesh" on for a
  part that was skinned; Apply then re-skins the bones `rebuild_graph_part` returns, and it returns every deform bone of the armature, the hold
  bone `DEF-hold` at the feet included. The recipe path returns only the part's own bones. Not a missing hold bone, not the IK (pole at 0.54 of
  the limb length against 0.55; elbow and upper arm move alike).
- **C3. "The bridge is small (239 lines, 8 hook lines)"** (`../BRIDGE.md` section 6). Measured against the earlier round's add-on: 17 changed lines
  in 5 existing files, plus `graphbuild.py` (239), `graph_arm.py` (205) and `recipes/arm_graph.json`.
- **C4. Speed cell of the table**: "16 ms graph run" is set against "52 ms build" of the recipe, which includes skinning; the graph's first build
  with skinning is 370 ms but also includes making the tree. There is no like-for-like number; the cell should say so.
- **C5. "Keeps the kit's data across a rebuild: only if the bridge restores it (done for ids, collections, hold bone)"**. Also lost on every
  graph run (measured, `results/rebuild_bfa.json`): extra bones and their keys (4 F-curves left unresolved), user constraints, user drivers,
  object and pose-bone properties, bone collection properties and user collections, custom shape and its scale (2 to 1), B-Bone segments
  (4 to 1), envelope distance (0.3 to 0, the kit sets envelopes after a drop), bone hide flag, the selection. An object parented to a bone stays
  parented and follows the bone's new rest place (36 mm for a 36 mm joint move); the kit's reseat code then puts it back.
- **C6. Recommendation** (`../BRIDGE.md` section 6). Option 1 is still the one the evidence supports, with two conditions the records should
  state: the bridge needs the guards of section 6 below before anyone uses it on a character (without them it silently deletes another part);
  and with today's Mantis a graph can only be a whole armature, so a graph "part" must not be offered next to recipe parts on the same character
  (one graph per character, as ask 2 says). The "Refitted armature" column is "not measured here" in every row, so the table compares two
  builders, not three.
- **C7. Licence** ("the maintainer's to settle", `../AUDIT.md` 3.5, table). Facts from the repository: `release/license/license.md` states that
  the program as distributed is GPL-3.0-or-later; 41 extension manifests under `scripts/addons_core/` already declare GPL-3.0-or-later, and
  `bfa_3Dsequencer` files carry that identifier. Shipping a GPL-3.0-or-later add-on is therefore the same kind of combination Bforartists
  already ships. The bridge itself only calls Mantis through `bpy`. This is not legal advice; it removes the licence as the open question and
  leaves maintenance.
- **C8. "It adds no panels to the 3D View"** (merge risk, 3.1). True for panels; it appends to the 3D View's Add > Armature menu, the node
  editor's Add and context menus and File > Import (read, `__init__.py` register).
- **C9. Ask 1** ("`update_tree` ... without `context.space_data`"). `update_tree(None, force=True)` already works without an editor (the bridge
  uses it). The real blockers: custom-property output sockets made in the editor's redraw, and per-tree caches built only in a file-load handler:
  with a Mantis tree in an open file, switching Mantis on prints 45 tracebacks and the tree cannot run until the file is opened again (measured,
  `results/enable_after_open.json`).
- **C10. Driver census** "3 of 3". True for the arm. What Mantis can write (read): the switch (`a`, `1 - a`, simple), the hook deformer
  (`(((1/b)*a)+...)/3`, simple: measured flag True) and the Driver node's expression, which is any text the author types (a Python-only example
  is not simple, measured) or a non-scripted Average/Sum/Min/Max type. So "no driver needs Python" is per graph, not per Mantis.
- **C11. Records.** `../BRIDGE.md` section 1 contains an absolute local path (the git checkout). The `SyntaxWarning` "at every start" appears only
  when the module is compiled (read; not printed in the review's runs, which used the existing bytecode cache). Tone is factual and respectful;
  no personal names; no process words found.
- **C12. `../TRY_ME.md`**: all six start lines pass `-DryRun` (measured; `-SelfCheck` was not run because it writes into the audit folder).
  "Not proven: a drag of the elbow handle with a real mouse" is now done with simulated mouse events. The bridge window loads the unpatched
  copy: Apply there shows defect D1.

## 4. Defects the builder's tests did not show

| # | where | what (measured unless marked) | patched |
|---|---|---|---|
| D1 | bridge `rebuild_graph_part` | Apply with "Skin the mesh" on (default for a skinned part) re-skins `DEF-hold` as an arm bone: feet get arm weight; IK probe 73 far vertices moved, max 41.3 mm (recipe 9, 8.5 mm); FK probe 66, max 87.5 mm (recipe 2, 3.5 mm). OpenGL and Vulkan identical | yes |
| D2 | bridge, mixed builders | Graph arm left, Builder = Recipe, arm right: the recipe arm joins the graph armature (hung from `fk_upper_arm.L`, the nearest bone, 297 mm away: the graph rig has no shared root). Adjust Rig, real drag of the left elbow, Apply: right arm 13 bones to 0, 3 F-curves unresolved, 5 vertex groups without bones, collection `Arm.R` left empty, status bar "Applied: Arm.L: 7 bones moved" (`screens/rmix_opengl_02_after_apply_left.png`); both backends | yes |
| D3 | bridge, name | the new rig is named "<mesh> Rig"; Mantis executes into any existing object of that name. Headless stand-in: an armature of that name lost 3 of 3 bones. When it happens (read): a kit rig built bones-only does not deform the mesh, so the drop sees no rig and asks for the same name | yes |
| D4 | Mantis | a run that fails half way is not rolled back: an exactly straight arm (zero-length pole bone) left 7 of 10 bones. In the bridge an elbow put on the line did not fail (rounding), and 1 mm off the line still gives a 253 mm pole, so the risk is low | no (Mantis) |
| D5 | Mantis | switching Mantis on with a Mantis tree in the open file: 45 tracebacks, the tree cannot execute until the file is opened again | no (Mantis) |
| D6 | Mantis | node group and schema nodes made by script print an init traceback (`socket_templates` is None); they work afterwards | no (Mantis) |
| D7 | bridge UI | the Builder menu is shown whether Mantis is there or not (read); its tooltip shows "BFA #7325 spike: ..." to the artist | no (cosmetic, spike) |

Not a defect, worth knowing: the light biped stands in a T-pose, and a 30 px drag of the elbow handle moves it 126 mm because the handle snaps to
the middle of the arm under the cursor.

## 5. Code reading

- `graphbuild.py` is clear and well commented; the "Mantis removes everything" limits are stated at the top. Two of its assumptions did not hold:
  that every deform bone of the armature belongs to the part (D1) and that the armature holds only this part (D2). It re-fetches the armature
  after a run and the bridge re-fetches the collection in `adjust.py`; no other bone, collection or constraint is held across a graph run in the
  kit copy (read: caches are keyed by names; `LAST_BUILT`, `OFFER` and `ADJ` store names and vectors).
- Armature-data properties survive a Mantis run (measured), so the bridge's restore of them is harmless but not needed.
- Conventions: every change is marked `BFA #7325`; the only new UI is one property (no operator without an icon, no label on panel titles).
  SPDX lines present, LF endings.
- Mantis (read): handlers are never removed at unregister and the tree-type test `['MantisTree, SchemaTree']` is one string (the 45-traceback
  cause the builder found); the manifest declares no `files` permission although the add-on reads and writes `.rig` files and reads widget files.

## 6. Patch (bridge copy only)

`code_patch/7325_review_bridge.diff` (25 changed lines, 2 files), applied in `code_patched/bfa_rigging/`. Mantis is not patched.
1. `graphbuild.rebuild_graph_part` returns only the part's own deform bones (D1).
2. `graphbuild.rebuild_graph_part` refuses, before Mantis runs, when the armature holds bones the part does not own (D2 safety net).
3. `graphbuild.build_graph_part` takes a free name ("... Rig.001") when the name is taken (D3).
4. `build.build_part` refuses a recipe part into an armature that holds a graph part, with a message (D2 at the drop).

| test (method) | before | after |
|---|---|---|
| live, real drag + Apply, IK probe: far vertices moved > 1 mm / max (`results/live/rg_*`, `rgp_*`) | 73 / 41.3 mm | 9 / 6.9 mm (recipe: 9 / 8.5) |
| same, FK probe | 66 / 87.5 mm | 2 / 3.9 mm (recipe: 2 / 3.5) |
| live, mixed builders (`rmix_*`, `rmixp_opengl`) | right arm 13 bones deleted at Apply | recipe drop refused: "this armature holds a part built by a graph, which rebuilds the whole armature: build this part on its own"; the graph arm's Apply works |
| headless, name taken (`results/bridge_edges_bfa*.json`) | 3 of 3 bones of the existing armature lost | kept; the arm is built in "BIPED Light Rig.001" |
| headless, Apply with a foreign bone in the armature | bone lost without a message | Apply refused with a message, bone kept |
| regression: every other check of the live main scenario, both backends | pass | pass |

Trade-off of item 2: a bone added by hand to a graph-built armature now blocks Apply of that part (with a message) instead of being deleted.

## 7. Not checked

- The snap and switch operator numbers (0.0212 mm, 0.0004 mm), the JSON export and import, the 576-node timings, the disable test: not re-run.
- What an artist sees in the UI when opening a file that still holds Mantis trees without the add-on: checked on the data only (undefined trees,
  no warning printed in Bforartists), not in a window.
- The bridge in plain Blender live; Linux and macOS; meshes over 40,000 vertices (the kit's proxy bind path); bodies other than the light biped.
- Hand-editing a graph in the node editor with the mouse; the hands-on launcher's `-SelfCheck` (it writes into the audit folder).
- The exact cause inside Mantis of the half-built armature on other failing inputs than the straight arm.
- Real Mantis rigs: none exist in the repository and none were provided, so no depth or rule census of an author-made rig.

## 8. Files written (all in this folder)

- `REVIEW.md` (this file).
- `code/`: `run.sh` (headless runner), `rboot.py` (enables Mantis from the patched copy, no bytecode), `r_probe_sockets.py`, `r_graph2.py`
  (own graph, save, reopen checks), `r_cmp.py`, `r_rebuild.py`, `r_bridge_edges.py`, `r_trace_follow.py`, `r_trace_weights.py`,
  `r_apply_weights.py`, `r_enable_after_open.py`, `r_parents.py`.
- `live/`: `run_live.ps1` (one window, watchdog on its own PID), `rl_bridge.py` (scenarios main, spine, mix, wtrace), `live_lib.py` (copy of the
  builder's helpers, writing here).
- `results/`: `g2_*.json`, `g2_compare.json`, `rebuild_*.json`, `bridge_edges_*.json`, `trace_*.json`, `tw_*.json`, `w_*.json`,
  `apply_weights_*.json`, `enable_after_open.json`, `hops_*.json`, `parents_MixRig.json`, `probe_sockets.json`, `live/*.json`.
- `screens/`: `rg_*`, `rgp_*`, `rr_*`, `rmix_*`, `rmixp_*`, `rs_*`, `rw_*` (OpenGL and Vulkan).
- `blend/`: the review's saved files (own graph with and without trees, live files after Apply), `logs/`.
- `code_patch/7325_review_bridge.diff`, `code_patched/bfa_rigging/`.

## Asks to the Mantis author: additions

The eight asks are concrete and fair; ask 1 should be reworded as in C9. Three more, each from a measurement above: roll the armature back (or
leave it untouched) when a run fails (D4); build the per-tree caches when the add-on is switched on with trees already open (D5); declare the
`files` permission in the manifest.
