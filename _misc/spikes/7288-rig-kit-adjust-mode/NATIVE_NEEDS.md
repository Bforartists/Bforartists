# What needs native (C++) support: the drag-and-drop rig kit (#7178 round 4, #7288 adjust mode)

Round 4's list, updated for the adjust mode (new entries 8 to 13 at the end of the numbered list; entry 1 is still the first need). "Size" is an estimate, not measured. Source references are to the checkout the prototype ran on. Entries marked "seen live" were observed in a real window with simulated mouse events (OpenGL and Vulkan).

## 1. Choosing between asset shelves (unchanged, still the first need)

- Artist sees: a part dragged out of the shelf starts the rig kit's drop and builds a rig. Without the prototype's wrap the shelf region keeps the built-in object shelf and the part lands in the scene as a plain armature object.
- Why: the shelf region shows ONE shelf, the first registered type whose `poll` succeeds, and keeps it while its poll holds (`update_active_shelf` in `editors/asset/intern/asset_shelf.cc`). There is no setting, no priority and no user choice.
- What the prototype does (a measure, not a fix): the switch `WindowManager.bfa_rig_kit` makes the built-in object and pose-library shelves answer "not available" while it is on (seen live, three tiles listed: Arm, Leg, Spine).
- Native fix: several shelves available for one space and mode with a user choice (a menu in the shelf header, remembered per area), or a priority flag on the shelf type.
- Size (estimate): small to medium.

## 2. A proxy of the target mesh (new in round 4); size and frame of the target

- Artist sees: a drag over a 198k-vertex sculpt that does not lag, and a drag over a mesh made of intersecting shells (fingers and a hand boolean-ed onto an arm) that finds the arm.
- What the prototype does: a voxel remesh of the evaluated mesh (the Remesh modifier on a temporary object, then the vertices snapped onto the real surface), 6,000 vertices, cached for the session and checked by a fingerprint of the evaluated mesh. Built in 23 ms (3k mesh) to 123 ms (198k) plus 25 to 60 ms for the thicknesses and the BVH tree; the search on it costs 23 to 28 ms median instead of 1.6 s.
- Why native: the proxy needs a temporary object linked into the scene and an evaluation of the depsgraph from Python (the mesh is read back through `new_from_object`), and the thickness of every proxy vertex is one Python call each (3.5 microseconds; 6,000 calls). A native query "inward thickness and medial point per vertex of an evaluated mesh, cached with the mesh and invalidated by its update" would remove the temporary object, the fingerprint and the loops, and could be shared with sculpt and weight tools.
- The finder's limits are metres of a 1.8 m human; they are scaled by the target's largest extent (outside a dead zone of 15 %): a body scaled 1.3 or 0.5 builds the same parts. The kit assumes the object's own frame (Z up, shoulders along X, facing -Y); a mesh turned in its data is refused or found wrong (stated in the status bar), and a mesh with a Mirror modifier is refused (the weights would live on the base half only). A native finder would read the rig description or the mesh's own up and front.
- Size (estimate): medium.

## 3. Highlight of the target mesh while dragging (new in round 4)

- Artist sees: the mesh the drop will adapt to drawn in white (its edges and a faint skin), named in the status bar. Seen live on both backends: the highlight followed the cursor over two meshes (A, B, A, B) and, with a mesh selected before the drag, only that mesh could be a target.
- What the prototype does: a draw handler with a line batch and a triangle batch built per object from the proxy or the real edges (every k-th edge above 60,000), 0.6 mm over the surface, depth tested.
- Native: the overlay engine's own outline / "active object" highlight for a pending target, in theme colours, and an asset drag that carries a "target kind" so the viewport highlights the candidates (meshes, bones, sockets) without a Python modal operator. Related to item 5.
- Size (estimate): medium.

## 4. A part's own data: limits, sockets, the trunk's crotch (new in round 4)

- The finder limits are part data now: `finder` block in the recipe (`radius_min`, `radius_max`, `length_expected`, `jump`, `jump_down`, `step_limit`, proportions, bend hint, side). They travel with the asset.
- Sockets: bones with `bfa_rig_socket` (kind: `limb_root`, `leg_root`, `head_root`, `digit_root`), `bfa_rig_socket_offset`, `bfa_rig_socket_side` (L, R, C) and `bfa_rig_socket_dir` (new: the direction a part dropped there points). The spine part creates five of them as hidden socket bones (collection "Sockets"): shoulders, hips, neck.
- `bfa_rig_trunk_zc` and `bfa_rig_trunk_xc` on the armature data: the height of the crotch and the x of the midline the spine found, read by the leg finder so a leg starts below the crotch and stays on its side. `bfa_rig_attach` / `bfa_rig_attach_side` on a bone: it hangs from a part's socket (or the root bone), so a spine built later can take it over. A proposal; a native description would hold "region of the body each part owns".
- `bfa_rig_body` is set by the spine (its hips bone): the description validator's one error in round 3 is gone when a spine exists.
- Decision, not only code: whether these are public rig description fields. Size (estimate): small if only properties.

## 5. Drop boxes and drop feedback for assets (confirmed, unchanged need)

- `AssetDragController::on_drag_start` runs `bl_drag_operator` as a plain operator and `get_drag_type` then returns nothing, so the window manager's own asset drag (drag image, drop boxes) is off. Python cannot register drop boxes. The add-on follows the mouse in a modal operator and draws its own target and preview (seen live on both backends).
- Seen live: the operator is invoked with `LEFTMOUSE` / `PRESS` for a drag and `LEFTMOUSE` / `RELEASE` for a click; `context.asset` does not exist at invoke; the part is found through `asset_library_type`, `asset_library_identifier` and `relative_asset_identifier`.
- Size (estimate): medium.

## 6. Weights (changed by the independent review of round 4)

- The Armature modifier divides a vertex's weights by their sum. So a vertex with 0.04 of one bone moves fully with it, and a vertex with no weight does not move at all. A "falloff" of weights therefore tears the mesh when a control is posed: the first version of this round left 38 to 2,265 vertices of the four test bodies without any weight and stretched edges up to 98 times (female foot lift: 342 edges over 4x).
- What the prototype does now (`build.finalize_weights`): after every build every vertex sums to 1 over the rig's deform bones. The first part gives what its falloff leaves over to the hold bone `DEF-hold` (a deform bone at the origin that is never posed), the spine to its own nearest bone; a vertex nobody reaches goes to the nearest bone; a part added later blends over the old weights (the old ones scaled by what the part takes), a spine built into a rig takes the hold weight over; weights of a bone far from a vertex are pruned; seams between owners are smoothed over a few edges (30 iterations, 5 edges); a vertex more than 4 cm on the left of the midline keeps no weight of a `.R` bone. The finder's patch gets full weight for every part, and a vertex clearly nearer to the new part than to any old bone (within 14 edges of the patch) is the part's.
- Native: a bind that guarantees normalised weights, owns the hold and the falloff, reports which bones failed (bone heat failed on the light biped's proxy and on the 3k arm's wrist vertices) and smooths seams between parts (the crotch between two touching legs is the place that still stretches: the A-posed female's inner thigh, 13 edges over 4x, largest 4.9x, when a foot is lifted 25 cm).
- Also native: weights for eyes, hair and clothes that sit on the body (separate objects stay behind; documented limit).
- Bind from the proxy is the prototype's answer to 20 s of automatic weights on 198k vertices (0.24 s: heat weights on the 6,768-vertex proxy, written to the real mesh at the nearest proxy vertex in steps of 1/64). Against the automatic bind on the same arm, posed: largest difference 15.9 mm, 99th percentile 7.3 mm (198k); on the 12.5k body the review measured 66.6 mm and 2.6 mm in another pose (the builder's pose: 37.6 and 2.0). On the 3k arm both binds leave the same wrist vertices without weight and are comparable.
- Size (estimate): medium.

## 7. Where a second part goes (new in round 4; revised by the review)

- Rule in the prototype: a part dropped on a mesh a kit armature already deforms is built into that armature; its root bones go to the nearest compatible socket within 18 cm of the found root, else to the spine's nearest bone, else to the rig's root bone (the report line says which and how far). A spine built later takes over the root-parented bones of earlier arms and legs (matching kind, side and position) and the IK hand and pole of an arm now ride with the shoulder socket (turning the chest moves the hands). This is a design decision for the rig description (parent spaces, which bone a limb hangs from), not only code.
- Size (estimate): part of the rig description work.

## 8. The adjust mode: handles, a header block, no modal (new in #7288)

- Artist sees: after a drop that needs a look, handles on the joints that move while the view is orbited, panned and zoomed; the name of each handle; the ghost bones and the bend arrow following live; a block in the middle of the 3D View header with Build / Cancel and the options. Seen live on both backends: right-mouse orbit, middle-mouse pan and the numpad keys all work while the handles are on.
- What the prototype does: a Python `GizmoGroup` with one Python `Gizmo` per handle (own `test_select`, `invoke`, `modal`), a draw handler for the ghost bones, the arrow and the names, and a wrap of `VIEW3D_HT_header.draw_xform_template` so the centre of the header shows our block while the mode is on.
- Limits seen: (1) the handle gizmo does not receive Alt+click in the Bforartists keymap (0 invokes in 2 tries), so Ctrl is the free-move key; (2) there is no way to draw into the centre of the header without replacing the transform settings there (the block takes their place while adjusting); (3) the header cannot report the width of a block, so the layout switches on the region width (inline options from 1150 px, an Options popover below); (4) a gizmo group needs `gizmo_group_type_ensure` / `unlink_delayed`, `PERSISTENT` cannot be combined with them (the first try raised); (5) the 3D View header does not collapse its menus when it is narrow: on a split view (538 px) they pushed Build and Cancel out of sight, so the add-on switches the area's `show_menus` (and `show_editortypemenu` below 560 px) with a timer while the mode is on and restores them; (6) Ctrl+Z in the window is the file's undo (Screen keymap), so the add-on needs its own history for handle moves and keymap items in both the 3D View and Screen keymaps, with a poll on the session; (7) handles that share a point (a socket and the arm's shoulder) are two gizmos on one pixel, and the prototype links them by distance (2 mm) at the start.
- Native: a pending-edit overlay region (a "tool options" strip in the viewport, centred, with an operator-defined set of buttons), handles as a gizmo type with snapping to the middle of an object's thickness along the view ray (the prototype does it with scene ray casts: entry and the next surface of the same object), and labels on gizmos.
- Size (estimate): medium.

## 9. Guesses from the object tree: node positions (new in #7288)

- Seen on the robot arm: the 60 empties of the tree all have the same world position (the scene graph was exported with the geometry baked, every pivot on one point). So "the pivots of the nodes" say nothing there; the prototype takes a node to be where its own pieces are (the centre of the meshes directly under it, else of those below it) and uses pivots only when they differ by more than 2 % of the tree's size. The joint names (a word list of 13 English words, a hint only) pick the nodes.
- Native: a rig-from-scene-graph importer that reads node transforms as they are but offers "node = centre of its geometry" when they carry no information; the word list belongs to the rig description work, with the languages the maintainer wants.
- Size (estimate): small.

## 10. Rigid parenting and skinning as opt-in (new in #7288)

- Rigid pieces are parented to the nearest deform bone with the world matrix kept (`parent_type = 'BONE'`, parent inverse = the inverse of the bone's rest matrix at its tail), the top of a sub-tree only when its pieces all go to one bone. Undo and "Remove Last Built Part" restore the old parents. Native: `Object.parent_set` with `BONE` and keep-transform does the same in one call from Python only through the operator; a function that returns the parent matrix of a bone-parented object (rest and posed) would remove the hand-made formula.
- Skinning stays an operator on the target (`parent_set` with `ARMATURE_AUTO`), on a single mesh, off by default unless the mesh is a closed, unweighted skin. Measured with heat weights: the alien arm (two meshes, many shells) tears (10,837 of 243,407 edges stretched over 4x, largest stretch 34.6x, when the elbow, the wrist and the shoulder are posed; live, both backends); the skeleton arm (2 % open edges) binds well (0 edges over 4x, largest 3.4x); envelope weights from the bones' envelope sizes (set from the measured limb radius) stretch more edges than heat weights on every body, also with the same hold bone as the heat bind (over 4x: light 105 against 0, heavy 1,472 against 34, female 965 against 10, male 839 against 23; the worst stretch is smaller, 14 to 21x against up to 36x); raw (no hold bone) light 37, heavy 203, female 364, male 260; on the alien arm raw 626 edges over 4x with a largest stretch of 524x, on the skeleton 101 against 0 (largest 38.5x against 3.4x). The prototype therefore skips weights for anything that is not a closed skin and says why in the header.
- Native: a skin method that reports where it failed (bone heat fails silently on open or self-touching surfaces and the prototype's fallback is "nearest bone, weight 1") and a way to weight several objects of a group together.
- Size (estimate): medium.

## 11. Data on the rig: anchors and options (new in #7288)

- The kit stores, on each part's bone collection, `bfa_rigging_anchors` (the landmarks, in the rig's space), `bfa_rigging_moved`, `bfa_rigging_recipe` (the recipe the part was built from, so it can be rebuilt without the asset), the options used, the guess; `bfa_rigging_kit` on the armature data tags the rig. Apply rebuilds in place: the recipe's expressions are evaluated again with the new landmarks and only the rest positions of the bones are written (names, ids, constraints, drivers, custom properties and keyed poses stay).
- Native: these belong in the rig description (landmarks per part, the options used) so a native adjust tool, the puppet tools and the importers read one record. A decision, not only code. Size (estimate): part of the rig description work.

## 12. Edit Mode and the adjust mode (new in #7288)

- Built: entering Armature Edit Mode on a kit rig shows the header block "Kit rig - Adjust Rig" (not forced; plain bone editing still works); inside adjust the same handles and Apply work, and Edit Mode is still on afterwards. The relation to propose is in FINDINGS (section 2 of the technical part).
- Native: a rig-level "edit with handles" mode of the armature editor (a tool in the Armature Edit Mode toolbar whose handles are the landmarks of the parts), sharing the gizmo type of entry 8. Size (estimate): medium, with entry 8.

## 13. Undo while a session is open (new in #7288)

- The adjust session lives in Python, outside the undo stack; the objects it holds are re-read by name before a build and an `undo_post` / `redo_post` / `load_post` handler ends the session when what it adjusts is gone. A native session would be an operator-less edit state in the window manager with its own undo push. Size (estimate): small, with entry 8.

## Carried over (unchanged)

- Thumbnails for part assets without a GPU round trip (a PNG is written by hand and loaded with `lib_id_load_custom_preview`): small.
- A stale asset list after a library entry is removed and added again (round 3 review, entry 16): the add-on keeps its library entry in the session preferences instead: small.
- Part recipes as data, not expressions (the prototype parses recipe expressions with a small whitelist): part of the rig description work.
- Crash to guard: replacing the `poll` of a built-in shelf class with a function that has a default argument ended in an access violation in `asset_shelf_poll` (`rna_ui.cc`): small.
- Crash to fix: `Object.ray_cast` on an evaluated mesh with an armature modifier (access violation in the mesh wrapper): not used; BVH trees and `Scene.ray_cast` instead.
- Overlay engine drawing ghost bones for a pending build in theme colours: small.
- Undo of the build: one `ed.undo` removes it (seen live in round 3, on both backends).

## Not native, a Python pitfall

In an orthographic view `region_2d_to_origin_3d` puts the ray origin half the clip range behind the eye (500 m with the default clip end), so a short cast never reaches the mesh; the add-on casts to 1e4 m.
