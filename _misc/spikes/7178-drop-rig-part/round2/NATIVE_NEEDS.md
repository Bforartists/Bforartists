# What needs native (C++) support: drag a part to a target and build it (#7178, round 2)

Round 1's list, updated by round 2. "Size" is an estimate, not measured. Source references are to the checkout read for round 1; the shelf behaviour is read from the source, not seen live.

## Confirmed (unchanged need)

1. Drop boxes and drop feedback in the 3D View for assets.
   - Artist sees: the asset image under the cursor and the target (a bone, a socket, a limb) lighting up while dragging.
   - Why Python cannot: `AssetDragController::on_drag_start` (`editors/asset/intern/asset_shelf_asset_view.cc`) runs `bl_drag_operator` as a plain operator and `get_drag_type` then returns nothing, so the window manager's own asset drag (drag image, drop boxes) is off. Python cannot register drop boxes. Round 2 follows the mouse in a modal operator and draws its own target and preview.
   - Size (estimate): medium.
2. The viewport's own highlight of a bone or socket while dragging.
   - Artist sees: the target lit the way a selected or hovered bone is lit by the overlay, not a ring drawn by an add-on.
   - Why: bone theme colours are readable from Python (`ThemeView3D`, `rna_userdef.cc`), but Python cannot ask the overlay engine to highlight a bone or a point that is not selected. Round 2's rings and ghost bones are polylines from a draw handler.
   - Size (estimate): small to medium.
3. A drag that crosses from the shelf into the viewport with proper region context.
   - Why: the shelf calls the drag operator with `InvokeRegionWin`, so the operator sees the area's WINDOW region, not the pointer's region. The viewport and the overlap regions (shelf, sidebar, toolbar, headers) are found by window coordinates in Python.
   - Size (estimate): small.
4. A Python way to resolve an asset reference to the asset, without the shelf's context.
   - Why: the shelf passes only three properties (`asset_library_type`, `asset_library_identifier`, `relative_asset_identifier`); `context.asset` is very likely missing during a drag. The C helper `find_asset_from_weak_ref` (`asset_menu_utils.cc`) is not exposed to Python. LOCAL and CUSTOM are rebuilt by hand; Essentials and online libraries are not resolved (not checked).
   - Size (estimate): small.
5. Thumbnails for part assets without a GPU round trip.
   - Why: `lib_id_generate_preview` uses the GPU, unsafe headless here; a PNG is written by hand and loaded with `lib_id_load_custom_preview`.
   - Size (estimate): small.
6. Socket data as first-class rig description data.
   - Artist sees: sockets light up for the kind of part being dragged, on any rig.
   - Round 2 uses four plain custom properties, all proposals: `bfa_rig_socket` (kind) and `bfa_rig_socket_offset` (float[3], bone rest space) and `bfa_rig_socket_side` on a bone; `bfa_rig_plug` on the part collection (the kind or kinds a part plugs into, comma separated). The rig description note keeps sockets as private build data (`bfa_rigging_`); a shelf drop by any add-on needs them public. A decision, not only code.
   - Size (estimate): small if only properties, medium with the overlay.
7. Draw handler data path on both backends.
   - Lines wider than 1 px use `POLYLINE_UNIFORM_COLOR`; round 2 draws about 40 to 60 polylines per frame. Not checked live on OpenGL or Vulkan. If it fails on Vulkan, a native overlay is the fix.
   - Size (estimate): unknown.

## Changed by round 2

8. A native, cheap "chord through one object" ray query (was: a native thickness-centre query).
   - Round 2 finds the limb with about 1,200 to 3,800 `Scene.ray_cast` calls per search (5 to 17 ms median on the bipeds, 91 ms worst in my runs and 154 ms in the review's, 45 ms on the 198k mesh). Python is workable but needs a throttle (20 ms budget, newest mouse position). A native query returning the entry and exit around a point along a direction, restricted to one object and to the surface pair nearest a given depth, would cut the per-step cost (two to four casts and the object skipping loop) and make the finder independent of scene size.
   - Size (estimate): small.
9. "Follow the limb" (was: large, not built in round 1).
   - Round 2 has a Python version (`tube.py`). It matches the T-pose template (2 to 21 mm in front, back, low-front views) and beats round 1 on A-posed bodies when the cursor is on the arm (elbow 15 to 220 mm against 219 to 287 mm in my runs; in the review's frontal views the elbow is still about half an upper arm off and the IK bends sideways, so it is "not yet" on A-posed bodies), but is weak in views along the limb, at junctions (shoulder pixel on an A-posed body picks the torso) and for the root joint estimate (13 to 17 mm best case). A native medial-axis or skeleton query on the whole mesh would be sturdier than ray walking.
   - Size (estimate): large.

## Added by round 2

10. Automatic weights for a few new bones only, restricted to a region, from a native call.
   - Artist sees: a part dropped on a bound body takes over its region without touching the rest, and a 200k-vertex mesh does not freeze the interface.
   - Why: Python builds a temporary armature and a mesh copy, runs the whole-mesh heat solve, then blends the result in within 1.5 x the limb radius (a drop on a bare full body must leave the rest of the body unweighted and still; the review measured up to 1,459 mm of motion when the whole body was bound to the arm). Bone heat left 772 of 2,990 vertices without any weight on the 3k sculpt (a fallback gives them the nearest bone) and took 20.9 s on 198k vertices, blocking the interface. A region-limited heat solve (only vertices near the new bones) would also remove most of that time.
   - Size (estimate): medium.
11. Undo of a build (verified headless; the earlier note that it could not be checked in background mode was wrong).
   - Artist sees: Ctrl+Z removes the whole part in one step.
   - Verified: `ed.undo_push` starts the undo system, then `ed.undo` runs with a window and screen override. The build through the operator (one call, UNDO flag) takes the stand from 17 to 30 bones and from 8 to 13 vertex groups; one undo brings back 17 bones, 8 groups, the old collections and every weight. Not seen: the modal drop operator pushing its step when it returns FINISHED (inferred from the exec path). After an undo the Python-side record of the last part is stale; the add-on checks that the stored part still exists before enabling Remove Last.
   - No native work needed for this item; it stays on the list only as a pointer.
12. A crash to fix: `Object.ray_cast` on an evaluated mesh with an armature modifier ends in an access violation in the mesh wrapper (`BKE_mesh_wrapper_vert_len` reached from `rna_Object_ray_cast`). Round 2 uses `Scene.ray_cast` and skips other objects instead.
   - Size (estimate): small.
13. The overlay engine drawing ghost bones for a pending build (a bone shape between two points with the theme's colours), instead of a polyline and a diamond.
   - Size (estimate): small to medium.

## Removed

Nothing from round 1's list became unnecessary. Item "Python way to resolve an asset reference" and the drag-threshold note stay as in round 1: the shelf applies its drag threshold before the operator starts and the start event only holds PRESS or RELEASE, so a drag builds on release and a click builds on the next click, as the Pose Library does.

## A Python pitfall, not a native need

In an orthographic view `region_2d_to_origin_3d` puts the ray origin half the clip range behind the eye (500 m with the default clip end), so a short cast never reaches the mesh; round 2 casts to 1e7 m.
