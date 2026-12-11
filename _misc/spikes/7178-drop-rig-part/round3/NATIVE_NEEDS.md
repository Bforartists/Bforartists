# What needs native (C++) support: the drag-and-drop rig kit (#7178, round 3)

Round 2's list, updated after the first live tests. "Size" is an estimate, not measured. Source references are to the checkout the prototype ran on. Entries marked "seen live" were observed in a real window with simulated mouse events (OpenGL and Vulkan).

## 1. Choosing between asset shelves (new, the cause of the round 1 and 2 failure)

- Artist sees: a part dragged out of the shelf starts the rig kit's drop and builds a rig. In rounds 1 and 2 it did not: the shelf region showed the built-in object shelf, so the part landed in the scene as a plain armature object, and the add-on's operator never ran.
- Why: the shelf region shows ONE shelf, the first registered type whose `poll` succeeds, and keeps it while its poll holds (`update_active_shelf` in `editors/asset/intern/asset_shelf.cc`). `VIEW3D_AST_object` polls true in Object Mode, so an add-on's own shelf for the same mode and space never becomes active. There is no setting, no priority and no user choice.
- What the prototype does (a measure, not a fix): a scene-independent switch `WindowManager.bfa_rig_kit` (icon toggle in the 3D View header and the sidebar tab Rig). While it is on, the add-on replaces `poll` of `VIEW3D_AST_object` and `VIEW3D_AST_pose_library` with a version that answers false, and `asset_poll` of the object shelf rejects assets tagged `bfa_rig_part`. The originals are restored at unregister. It works (seen live), but it patches other code's classes and two add-ons doing it would fight.
- Native fix: let several shelves be available for one space and mode and let the user pick (a menu in the shelf header, remembered per area), or give the shelf type a priority / `bl_options` flag so a mode-specific shelf wins. Also useful for the pose library and any future tool shelf.
- Size (estimate): small to medium.

## Confirmed (unchanged need)

2. Drop boxes and drop feedback in the 3D View for assets.
   - Artist sees: the asset image under the cursor and the target (a bone, a socket, a limb) lighting up while dragging.
   - Why Python cannot: `AssetDragController::on_drag_start` runs `bl_drag_operator` as a plain operator and `get_drag_type` then returns nothing, so the window manager's own asset drag (drag image, drop boxes) is off. Python cannot register drop boxes. The add-on follows the mouse in a modal operator and draws its own target and preview (seen live).
   - Size (estimate): medium.
3. The viewport's own highlight of a bone or socket while dragging (theme colours, overlay engine) instead of rings from a draw handler.
   - Size (estimate): small to medium.
4. A drag that crosses from the shelf into the viewport with proper region context.
   - Seen live: the operator is invoked with the start event `LEFTMOUSE` / `PRESS` for a drag (the press that began it) and `LEFTMOUSE` / `RELEASE` for a click. The region is the shelf's, so the viewport is found by window coordinates in Python.
   - CORRECTED after the review: the size of the first move does not matter. A drag in a window with a fresh settings folder fails because the start splash takes the first click; with an existing settings folder the first drag starts at once (live on OpenGL). Not checked with a real hand.
   - Size (estimate): small.
5. A Python way to resolve an asset reference to the asset, without the shelf's context.
   - Seen live: `context.asset` does NOT exist at invoke (both backends). Only `asset_library_type` (CUSTOM), `asset_library_identifier` ("Rig Kit Parts") and `relative_asset_identifier` ("parts.blend\Object\Part Arm") arrive. The add-on rebuilds the file path by hand and reads the part from the file. Essentials and online libraries are not resolved (not checked).
   - Size (estimate): small.
6. Thumbnails for part assets without a GPU round trip (a PNG is written by hand and loaded with `lib_id_load_custom_preview`).
   - Size (estimate): small.
7. Socket data as first-class rig description data. The prototype uses plain custom properties, all proposals: `bfa_rig_socket` (kind), `bfa_rig_socket_offset` (float[3], bone rest space), `bfa_rig_socket_side`, new in round 3: `bfa_rig_socket_dir` (float[3], armature space, the direction a part built on a socket with no mesh points in), and `bfa_rig_plug` on the part. A decision (public or private data), not only code.
   - Size (estimate): small if only properties, medium with the overlay.
8. Draw handler data path on both backends. Round 3 result: seen live on OpenGL and Vulkan. `POLYLINE_UNIFORM_COLOR` lines and translucent `UNIFORM_COLOR` triangles look the same on both (green-tinted pixels in the viewport: identical counts in 12 of 14 compared screenshots, within 9 pixels in the other two; at most 70 of 374,400 pixels differ by more than 40 levels). No native need remains from this item; the overlay engine (item 3) is still the better home.

## Changed by round 3

9. "Follow the limb" (round 2: large; round 3 has a Python version that does not depend on the view).
   - `limb.py` measures the mesh: inward ray from every visited vertex, thickness and medial point, growth over the mesh connectivity while the thickness stays similar. Same answer from every view (spread 0 mm for the same surface point). On an A-posed female body the deform heads are 10 / 11 / 13 mm from the reference joints (round 2: 70 / 108 / 21 mm).
   - Final code (review round): a hand aim finds the whole arm (the growth continues through the junction into the parent limb), the torso is refused by length, and the preview paints only the stretch the planned bones run through. Still open: legs (a thigh is as thick as the pelvis, so the growth covers the body; a tighter jump limit isolates the leg but also lets a chest seed grow into an arm rooted at the neck, and the arm part is shorter than a leg), the A-posed male hand (a hand next to the thigh: 20 of 24 refused) and clothes (a dressed body's shirt, trousers and hair keep no weights).
   - Python limits that a native version would remove: about 10 microseconds per visited vertex, so a limb of 75,000 vertices (the 198k-vertex sculpt) costs about 1 s to 1.9 s and then mostly fails the "patch grew over the whole mesh" rule (3 of 12 seeds found); the root joint is the geometric junction, which differs from a rig's own shoulder by up to +-5 cm along the limb across the four bodies tested.
   - A native medial-axis / thickness query on the evaluated mesh (cached per mesh, thickness per vertex) would make it instant on dense meshes and could be shared with sculpt and weight tools.
   - Size (estimate): medium.
10. The ray query (round 2: "chord through one object") is replaced by a BVH tree of the target object (`mathutils.bvhtree.BVHTree.FromObject`). It is fast enough; no native need remains for the walk. `Scene.ray_cast` is still used for the cursor ray.

## Carried over from round 2 (not re-tested this round)

11. Automatic weights for a few new bones only, restricted to a region, from a native call. Round 3 made the bare-mesh build region-limited in Python (weights fall off to nothing at 1.6 x the limb radius beyond the patch; 0 of 6,158 far vertices of the female body moved when the part was posed, against all of them in round 2), but the heat solve still runs on the whole mesh first (about 190 ms on 12,500 vertices; 20 s on 198k vertices in round 2, not re-run). A region-limited heat solve would remove that cost.
12. Undo of the build. Seen live: one `ed.undo` after a release on the torso stand removes the arm (17 bones again), on both backends. No native work needed.
13. A crash to fix: `Object.ray_cast` on an evaluated mesh with an armature modifier ends in an access violation in the mesh wrapper (`BKE_mesh_wrapper_vert_len` from `rna_Object_ray_cast`). Round 3 uses a BVH tree and `Scene.ray_cast` and skips other objects instead.
14. The overlay engine drawing ghost bones for a pending build (a bone shape between two points with the theme's colours), instead of a polyline and a diamond.
15. A crash seen while building this round: replacing the `poll` of a built-in shelf class with a function that has a default argument ended in an access violation in `asset_shelf_poll` (`rna_ui.cc`, calling the Python class). A closure without default arguments works. Worth a guard in the C side (check the callable's signature), small.

## Added by the review of round 3

16. A stale asset list after a library entry is removed and added again.
   - Seen live: after the add-on is disabled and enabled in one session, the shelf of the same add-on shows "No assets found" and no drag starts, whether the library entry is added again under the same name or a new name. `asset.library_refresh` in the shelf context and switching the shelf's library did not help (review). Keeping the entry in the session's preferences works (live, both backends), so the add-on now leaves it there. Why the shelf's cached list does not recover was not found; a refresh that really rebuilds the list for a library whose entry changed, or removing an entry cleaning the shelf's settings, is the native side.
   - Size (estimate): small.
17. Part recipes as data, not expressions.
   - The recipes' bone positions are expressions stored in a custom property of a part asset, i.e. in a file that may not be ours. The prototype parses them with a small whitelist (numbers, names, `+ - * /`, unary minus, the vector helpers) instead of `eval`. A native design should keep recipes as data (typed fields) so a part file cannot carry code at all.
   - Size (estimate): part of the rig description work.
18. Weights for clothes that sit on a body.
   - A dressed body's clothes (shirt, trousers, shoes, hair) get no weights from a drop on the body and stay behind when the new arm moves. A native transfer of the new weights to meshes parented to or lying on the body would close it.
   - Size (estimate): medium.

## A Python pitfall, not a native need

In an orthographic view `region_2d_to_origin_3d` puts the ray origin half the clip range behind the eye (500 m with the default clip end), so a short cast never reaches the mesh; the add-on casts to 1e4 m.
