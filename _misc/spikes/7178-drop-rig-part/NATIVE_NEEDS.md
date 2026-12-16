# What needs native (C++) support: drop a rig part (#7178)

Sizes are estimates, not measured. Source references are to the checkout read for this work; the shelf behaviour is read from the source, not seen live.

1. Drop boxes and drop feedback in the 3D View for assets.
   - Artist sees: the asset image under the cursor and the target (a bone or a mesh) lighting up while dragging.
   - Why Python cannot: `AssetDragController::on_drag_start` (`editors/asset/intern/asset_shelf_asset_view.cc`) runs `bl_drag_operator` as a plain operator and `get_drag_type` then returns nothing, so the window manager's own asset drag (drag image, drop boxes) is off. Python cannot register drop boxes.
   - Size: medium.
2. The viewport's own highlight of a bone or socket while dragging.
   - Artist sees: the target lit the way a selected or hovered bone is lit by the overlay, not a ring drawn by an add-on.
   - Why: the bone theme colours are readable from Python (`ThemeView3D.bone_pose_active`, `bone_pose`, `bone_solid` and others in `rna_userdef.cc`), so the colour itself is not the missing part. What Python cannot do is ask the overlay engine to draw its own highlight for a bone or a point that is not selected. Our ring is a separate polyline from a draw handler.
   - Size: small to medium.
3. A drag that crosses from the shelf into the viewport with proper region context.
   - Artist sees: a drag that works over any region and ends cleanly if released over a header or the shelf.
   - Why: the shelf calls the drag operator with `InvokeRegionWin`, so the operator sees the area's WINDOW region, not the pointer's region. We find the viewport from window coordinates and, since the WINDOW region lies under the shelf, sidebar, toolbar and headers (region overlap), we skip points inside those regions. In a quad view or a second window the lookup is ours.
   - Size: small.
4. A Python way to resolve an asset reference to the asset, without the shelf's context.
   - Artist sees: dragging a part from any library (Essentials, online, custom, local) works the same.
   - Why: the shelf passes only three properties (`asset_library_type`, `asset_library_identifier`, `relative_asset_identifier`). `context.asset` is very likely missing during a drag (the item is made active after the call). The C helper `find_asset_from_weak_ref` (`asset_menu_utils.cc`) is not exposed to Python, so the add-on rebuilds the file path itself: LOCAL by name, CUSTOM from the preferences' library list; Essentials and online libraries are not resolved (not checked).
   - Size: small.
5. Thumbnails for part assets without a GPU round trip.
   - Artist sees: a picture of the part in the shelf right after it is made.
   - Why: the generator `lib_id_generate_preview` uses the GPU, which is unsafe headless here. We write a PNG by hand and load it with `lib_id_load_custom_preview`.
   - Size: small.
6. A native, cheap "thickness centre" ray query.
   - Artist sees: the same placement with a clothing-aware choice of the body, at any mesh size.
   - Why: Python casts one ray at a time through `scene.ray_cast`; the 198k mesh costs 33 to 50 ms for the first call (tree build) and about 0.07 ms later: enough for a drop. A query returning all hits along a ray, per object, with parent and shell information would avoid 2 to 24 casts and the object-choice rule written in Python.
   - Size: small.
7. Socket data as first-class rig description data.
   - Artist sees: sockets light up for the kind of part being dragged.
   - Why: `bfa_rig_socket` (kind) and `bfa_rig_socket_offset` (float[3], bone rest space) are plain custom properties we propose; native code would read them for the overlay and for part matching. The rig description note keeps sockets private build data (`bfa_rigging_`), so this is a decision, see `FINDINGS.md` 3.6.
   - Size: small if only a property, medium with the overlay.
8. A "follow the limb" fit (level 2 of the plan) instead of the bounding-box axis stand-in.
   - Artist sees: markers that follow a bent or A-posed arm. On A-posed bodies the T-pose template is 219 to 287 mm (elbow) and 432 to 530 mm (wrist) off.
   - Why: needs a medial axis or skeleton estimate of the mesh near the drop point; too heavy in Python on a 198k mesh.
   - Size: large.
9. Draw handler data path on both backends.
   - Artist sees: the same preview on OpenGL and Vulkan.
   - Why: not checked live. Lines wider than 1 px use `POLYLINE_UNIFORM_COLOR` as advised by the onion-skin research. If the preview fails on Vulkan, a native overlay is the fix.
   - Size: unknown.

Not a native need, a Python pitfall: in an orthographic view `region_2d_to_origin_3d` puts the ray origin half the clip range behind the eye (500 m with the default clip end; 300 m with auto clipping at 3 m view distance), so a cast of 20 m never reaches the mesh. Cast far (here 1e7 m) or start the ray at the eye plus the clip start.

Removed from an earlier version of this list: "a keymap-free release to place with the shelf's own drag threshold". The shelf applies its drag threshold before the operator starts, and the event state at that moment only holds PRESS or RELEASE, so the Python operator decides the same as the Pose Library (release confirms after a drag, the next click confirms after a click). Nothing native is needed for it.
