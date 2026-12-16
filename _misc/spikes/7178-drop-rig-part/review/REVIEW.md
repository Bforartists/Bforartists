# Review: #7178, drop a rig part from the asset shelf and fit it inside a mesh

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core), headless only (`-b -Y --factory-startup`, private settings and temp folders inside `review/`). No window was opened, the GPU was never initialised, no draw function was run. Every number below comes from a file in `review/results/`, made by the scripts in `review/scripts/` (written for this review; the prototype's tests were not re-run). Source references are to the current checkout.

## 1. Verdict

**Ready for the hands-on with warnings, and only with the review patch applied (or TRY_ME changed).** The placement method holds as reported: centre of thickness puts the root within 0.2 to 4 mm of the reference joint in frontal views and a hand drop's error is mostly the aim. The socket snap data path and the asset file hold too. Four defects would spoil the hands-on as written:

- Every drop in an **orthographic** view places nothing. Numpad front, side and top views are orthographic with the default Auto Perspective.
- A release over the asset shelf, sidebar or toolbar places the part on the mesh behind it.
- A part from a **Custom** asset library cannot be resolved.
- A Python error during the drag (one bevelled curve under the cursor is enough) leaves the preview handler and the crosshair cursor behind.

All four are small and patched in `review/code_patched/`. Three findings need a decision, not a patch:

- The confidence flag misses 4 to 12 cm errors at 60 degree views.
- The "largest object" rule takes the wrong mesh when two separate meshes are in line.
- The proposed `bfa_rig_socket` conflicts with the rig description note. It is also placed at the parent bone's head, 209 mm from where the arm attaches.

## 2. Holds (reproduced; builder's number, then the review's)

Method of the review: own camera in pixels (region 1500 x 900, 50 mm lens on a 36 mm sensor, eye 5 m and 2.5 m from a chest-height target; orthographic 2.5 m wide), 13 views (the builder's 7 plus back 3/4, high front 30 degrees down, front turned 15, 30 and 60 degrees toward the arm, side from the right), own jitter: Gaussian aim error, 4 mm per axis, cut at 10 mm, 20 drops per view and mode (median aim error 4.8 mm, against about 7 mm in the builder's uniform 1 cm disc). Template read from `assets/rig_parts.blend` through the module's own reader. Error = distance to the reference joint in the mesh object's local space.

| Claim | Builder | Review |
|---|---|---|
| Reference frame | rig mesh = `BIPED Light` vertices, 0.0 mm | 0.0 mm, light and heavy. Rig mesh is parented to the rig with an identity parent-inverse and basis, so armature space = mesh local space. The +8 m Y offset is removed by comparing in local space (`r1_*.json` frames) |
| Right bones | `DEF-upper_arm.L`, `DEF-forearm.L`, `DEF-hand.L` heads | Correct. The upper-arm head is the shoulder ball joint, not the clavicle (`DEF-shoulder.L` head at x 0.02 m). Chain continuity 0.0 mm (`.001` tails meet the next heads) |
| Both-sided hits | 20 of 20 rays: 2 hits, front then back facing | Light: 48 of 48 random-direction rays through upper arm, forearm, right upper arm and torso give 2 hits, 48 of 48 alternate entry and exit. Heavy: 48 of 48 even counts (2 hits: 12, 4: 2, 6: 29, 8: 5), all alternating |
| Floor, front/back/low, light ortho | 0.2/2.0/0.1, 0.7/1.9/0.0 mm | 0.2/2.0/0.1, 0.7/1.9/0.0 mm (identical) |
| Floor, top ortho | 7.5/0.0/0.0 mm | 7.5/0.0/0.0 mm |
| Side view fails | 195/470/700 mm ortho, flagged doubtful | 195/470/700 mm; all 240 side-view drops (two side views, 3 modes, both bipeds) flagged doubtful |
| 38 mm wrist in a 3/4 view (hand in the ray) | 4.9/3.5/38.0 mm floor; 38.8 median, 99.5 max | 4.9/3.5/38.0 mm floor; 39.5 median, 93.2 max. This is the view with the eye in front and on the character's **left** (the arm's side). The builder calls it "front-right" (seen from the viewer) |
| Hand drop, frontal views | median 4.2 to 8.5, max 8.8 to 10.6 mm | front, back, low, high, 15 and 30 degree turns, 3 modes: median 3.8 to 6.6, max 6.8 to 11.3 mm. The error stays at the size of the aim error |
| Hand drop, top and 45 degree views | median up to 13.6, max up to 29.6 (one wrist: 38.8 median, 99.5 max) | top: median 3.3 to 8.9, max 8.3 to 12.8; 45 degrees, 5 m perspective: median 5.4 to 15.1, max 13.0 to 48.9 mm |
| Right arm mirrors | 0.66/2.27/0.22 mm, side R | 15 of 15 exact drops on the right shoulder (5 views x 3 modes) give side R, errors equal to the left arm's (front ortho 0.2/2.0/0.1 mm) |
| Heavy biped, clothes rule | body chosen; same pattern | body chosen in 1560 of 1560 drops; same pattern (front ortho floor 0.2/2.7/0.6 mm) |
| Confident means inside (sculpts) | 548 of 549 markers | 1203 of 1204 by ray parity (low mesh 583/584, 198k mesh 620/620) |
| Timing | 0.036 ms light; 198k first call 36.6 ms | light 0.036 ms median of 40 calls; 198k first call 36.5 ms, later 0.077 ms median |
| Asset file | tag, properties, custom preview, recipe | loads; asset mark; tag `bfa_rig_part`; five custom properties; preview 128 x 128 px, custom (read without generating); recipe 7579 characters, equal to `7179_arm_noscript/code/recipes/arm.json` byte for byte |
| Socket snap 3 cm / 8 cm | snaps / does not; root 0.0 mm from socket | same in all 8 view-mode cases; the edge lies between 4.5 cm (snaps) and 5.5 cm (does not); root 0.0 mm from the socket; preview gains a ring in the socket colour (`r4_socket.json`) |
| Handlers end on every normal path | 36 of 36 checks | Esc, right button, release or click with nothing under the cursor: 0 handlers left in the original and the patched copy (`r3c_*.json`) |
| Launcher | parser 0 errors, dry runs | PowerShell 5.1 parser: 0 errors. All 12 dry runs (2 backends x 3 subjects x with and without `-WithRig`) carry the right `--gpu-backend` and rig argument; an invalid backend is rejected; work folder 70/70 files before/after. `launch_user.py` run headless (its window timer removed before it could run): registers the operator and the shelf, appends `Part Arm` as a local asset, adds the `Rig Parts` library, sets "Follow limb axis" only for sculpt, prints `DROP READY` and the GPU backend from the timer. `-WithRig` puts `spine_3` 0.0004 mm from the shoulder; with the sibling file missing (simulated in `review/launch_sim/`) it logs a line and adds nothing, no error |

## 3. Changes (claims that are wrong, overstated or unproven)

1. **"0 to 15 mm in top and three-quarter views."** True only up to 45 degrees. The confidence flag does not catch the error at 60 degrees. Front view turned 60 degrees toward the arm:
   - Shoulder floor 36 to 50 mm.
   - Wrist floor up to 60 mm; hand-drop max up to 120 mm at 2.5 m.
   - All 120 drops (light and heavy) still state "ok".

   The shoulder ray is 240 to 300 mm thick there, under the 350 mm limit. A closer camera also hurts: at 2.5 m with the eye on the character's right, the 3/4 shoulder floor is 20.6 mm (13.0 at 5 m).
2. **Sculpt inside rate 88.8 % and 92.9 %.** Those numbers come from slice-centroid drops with the other mesh hidden. The review used random points inside the mesh, 13 views, and both meshes visible, as in the launcher's sculpt window. Inside rate by ray parity:
   - 761 of 1011 markers (75.3 %) on the 3k mesh, 859 of 1170 (73.4 %) on the 198k mesh.
   - By marker: shoulder 100 %, elbow 73 % / 71 %, wrist 53 % / 49 %.

   On the 3k mesh, 53 of 390 drops were taken by the 198k mesh (see defect 7). The flag claim itself holds.
3. **"Inside" is not "at the joint".** On four A-posed Rigify bodies (`r1b_*.json`, arms 52 to 68 degrees below horizontal), the shoulder lands 0 to 14 mm from the joint in frontal views. The T-pose template then misses: elbow 219 to 287 mm, wrist 432 to 530 mm (flagged doubtful). "Follow limb axis" turns the arm along the body's height instead. On the female stylized body that gives elbow 173 mm and wrist 284 mm, all markers inside the mesh and state **ok**. The record warns about A-poses. It should also say that "Follow limb axis" must not be used on a whole body.
4. **FINDINGS 3.3 timing numbers are not in the result files:**
   - "0.081 ms 198k arm": the file says 0.075.
   - "36.6 ms": the file says 36.4.
   - "0.8 ms first call simple arm": the file says 0.89.

   They come from an earlier run.
5. **"The shelf region's context provides `asset`" (FINDINGS 3.5) and "the operator is started in the shelf region" (NATIVE_NEEDS 3).**
   - The shelf calls the drag operator with `InvokeRegionWin`. That switches the context region to the area's active WINDOW region before `invoke` (`wm_event_system.cc`, `wm_operator_call_internal`).
   - `asset` comes from the shelf region type's own context callback (`space_view3d.cc`, `art->context = asset::shelf::context`).
   - The dragged item is set active only after the call (`on_drag_start`, `item.set_state_active()`).

   So during a drag, `context.asset` is very likely missing, or is the previously active item. Inferred from the source, not seen live. The properties are the only route.
6. **NATIVE_NEEDS 4: "the event value at start is not documented; a Python operator guesses".**
   - Called without an event, the operator gets `window->eventstate` (`wm_event_system.cc`). That state only ever holds PRESS or RELEASE of the last button or key (`wm_event_state_update_and_click_set_ex` asserts it).
   - A drag starts with LEFTMOUSE PRESS, so release confirms. A click activates on release, so the next click confirms.
   - The prototype's rule (`CLICK_DRAG` or `PRESS` = release mode) therefore decides the same as the Pose Library's `event->val != KM_RELEASE`. `CLICK_DRAG` never occurs.
   - The UI applies the drag threshold before `on_drag_start`.

   Entry 4 needs no native work for the decision.
7. **NATIVE_NEEDS 2: "the theme colour for bones is not given to Python drawing".** It is. `ThemeView3D.bone_pose_active`, `bone_pose`, `bone_solid` and others are in RNA (`rna_userdef.cc`). What needs native work is the highlight drawn by the overlay engine itself.
8. **"Resolve CUSTOM library file by properties" (T3) and "the Custom library route is covered" (task 3.6).** The test passed the string `'CUSTOM'` directly. The integer the shelf really writes is read back as `''` (defect 2), so the route was not covered.
9. **Socket test and `-WithRig`.** Both move the sibling armature about 209 mm so that `spine_3`'s head sits on the shoulder. With the rig aligned to the body as built:
   - `spine_3`'s head is 209 mm from the shoulder joint.
   - A drop on the shoulder does not snap (0.6 to 6.9 mm placement, normal).
   - A drop on `spine_3` snaps the arm's shoulder marker into the chest centre: 209 mm off.

   In the `-WithRig` window, the sibling's own arm bones therefore stand 209 mm off the character's arm.
10. **TRY_ME:**
    - "Release outside the viewport: nothing placed": over the shelf, sidebar, toolbar or header it places (defect 4).
    - "The first line of the log says DROP READY": the log is appended across sessions, and with `-WithRig` the socket line comes first.
    - Steps 1 to 4 in numpad views place nothing (defect 1).

## 4. Defects the builder's tests did not show

1. **Orthographic views never hit (major).** `RegionView.ray_at` uses `region_2d_to_origin_3d`. In an orthographic view the origin lies half the depth range behind the eye: `[-clip_end/2, clip_end/2]` (`camera.cc`, `BKE_camera_params_from_view3d`). With BFA Auto Clipping, `clip_end = 2 x far_auto`, and `far_auto` is at least 100 x the view distance (`view3d_auto_clip.cc`). `place_part` casts at most 20 m.
   - Measured with a stand-in region and RegionView3D carrying matrices built the same way, the real `bpy_extras` function, and the operator's own `place()` (`r6_ortho_origin.json`):
     - Origin 500 m back (clip_end 1000, the value saved in the subject files' 3D views).
     - Origin 300 m back (auto clip at 3 m view distance).
     - Origin 20 m back even at clip_end 40.
     - All five settings: state **miss**.
   - With a long ray: ok, shoulder 0.23 mm.
   - Auto Perspective and region overlap are in the default preferences (`DNA_userdef_types.h`).
   - A perspective eye more than 20 m from the body also misses.
2. **`asset_library_type` numbering.**
   - The Python enum numbers its items 0 to 4.
   - The shelf writes the C values with `RNA_enum_set`: LOCAL 1, ALL 2, ESSENTIALS 3, ONLINE_ESSENTIALS 4, CUSTOM 100 (`DNA_asset_types.h`; read from the Pose Library operator's RNA).
   - Python reads them back (`r3_module_original.json`): CUSTOM as `''`, with a "current value '100' matches no enum" warning; ESSENTIALS as `ONLINE_ESSENTIALS`; ONLINE_ESSENTIALS as `CUSTOM`. LOCAL works by coincidence (1 = 1).
   - A drag from the "Rig Parts" library the launcher adds ends in "no asset to place" (context.asset absent, see change 5).
3. **An error inside `modal` or `invoke` leaks the preview handler and the modal cursor.**
   - When Python raises, the modal result falls back to its RNA default, FINISHED (`rna_wm_api.cc`), and `cancel()` is not called.
   - Measured with a stand-in operator: modal error, handlers 1 before and 1 after. Invoke error after `modal_handler_add`: 0 before, 1 after.
   - The stuck handler keeps drawing the last preview, and `cursor_modal_restore` is never called.
4. **Release over an overlapping region places.** With region overlap, the 3D View WINDOW region lies under the asset shelf, its header, the toolbar, the sidebar and the tool header (`area.cc`, `ED_region_is_overlap`). `view3d_under_mouse` checks only the WINDOW rectangle. Stand-in screen: over the shelf, shelf header, sidebar, toolbar and header, all 5 count as the viewport (`r7_region_lookup_original.json`). The preview also shows while the cursor is still over the shelf.
5. **A bevelled curve in the ray raises.** `scene.ray_cast` returns the curve object. `pick_body` reads `evaluated.data.vertices`, which fails: `AttributeError: 'Curve' object has no attribute 'vertices'` (`r3b_nonmesh.json`). Inside the operator this is defect 3. Text and metaball objects were not hit; a plain mesh plane is skipped correctly.
6. **A second marker set on the same side** is named `Markers arm.L.001`, with children `MK arm.L shoulder.001` and so on. `marker_sets_geometry` reads the marker name from the object name, so only one of two sets gets its lines (1 polyline for 2 sets). A build step reading markers by name would miss them too.
7. **"Largest mesh" body rule across separate meshes.** In the sculpt window both arms are visible. 53 of 390 drops on the 3k mesh chose the 198k mesh: 44 in the two side views, 5 at 60 degrees, 4 in 3/4 views. The markers went into the other arm. The rule is meant for clothes shells, which overlap the body. It cannot tell two characters or two parts apart.
8. **Socket snap is depth-blind.** `find_socket` takes the socket nearest to the ray line anywhere along the ray. From the character's right, a drop on the right shoulder snapped to a socket on the left shoulder, 1.08 m behind the first surface. A snapped root is always marked confident.
9. **`DropSession.end()` after `unregister()`** raises `ValueError: callback_remove(handler): null handler given...`. This happens when the module is reloaded during a drag. Minor.

## 5. Code reading

- **Release-confirm rule:** equivalent to the Pose Library for the two real event values (change 6). `self.init_type` is stored but never used. The Pose Library also checks that the release comes from the same button; harmless here because the shelf drag is left-button only.
- **Asset resolution:**
  - Properties first: LOCAL works; CUSTOM is broken (defect 2); ESSENTIALS and ONLINE_ESSENTIALS fall through to `context.asset`, which a drag most likely does not have (change 5).
  - Python has no API to turn the weak reference into an asset. The C helper `find_asset_from_weak_ref` (`asset_menu_utils.cc`) is not exposed. This belongs in NATIVE_NEEDS (small).
  - The CUSTOM path splits `<file>.blend/Object/<name>`. Correct for files in subfolders.
- **Region search:** window coordinates against `region.x/y/width/height`, correct. It ignores overlapping regions (defect 4). Quad view returns the right quarter, because each WINDOW region has its own `data` (reading).
- **Draw handlers:** begin adds and end removes on confirm, cancel, Esc and right button. They are not removed on an exception (defect 3). Cursor: `cursor_modal_set` in begin, `cursor_modal_restore` in end; the same gap.
- **`asset_poll`:** `asset.id_type == 'OBJECT'` and the tag name in `asset.metadata.tags`, matching the RNA (reading; only stand-ins can run headless).
- **Preview split:**
  - `_draw_polylines` only turns `preview_geometry` and `marker_sets_geometry` output into `POLYLINE_UNIFORM_COLOR` batches. The uniform names `viewportSize`, `lineWidth` and `color` are right for that shader.
  - The draw functions were never executed headless, by the builder or here.
  - The persistent handler parses JSON for every marker set on every redraw of every 3D View. Cost not measured.
- **Conventions:**
  - Operator buttons carry icons (`TRASH`, `EMPTY_DATA`, `BONE_DATA`). The panel title and labels carry none. The checkbox "Follow limb axis" comes before its label (non-split `layout.prop`). Plain words.
  - Shelf flags: `DEFAULT_VISIBLE` only, `bl_activate_operator` and `bl_drag_operator` in `BFA_RIG_OT_drop_part` form, which `WM_operatortype_find` accepts (the operator's `idname()` equals the string).
  - Module 451 lines, placement 162 (budgets 500 / 200).
- **Naming against the rig description note** (`_misc/anim-rig-08-rig-description.md`, section 2.2):
  - "The rigging add-on's private build data (recipe, markers, sockets) uses `bfa_rigging_` and is never part of the description." The proposed `bfa_rig_socket` uses the description's reserved prefix and should be `bfa_rigging_socket`.
  - `bfa_part_*` and `bfa_marker_*` are build data under yet another prefix.
  - A socket at a bone's head cannot express "the shoulder on the chest bone" (change 9). It needs either an offset in the parent's rest bone space (as the note does for pivots) or the child-side bone that starts at the attach point.
  - Gating sockets on `bfa_rig_version` mixes build data with the description.
- **What it reads:** `find_sockets` reads only `bfa_rig_version` on the armature data and `bfa_rig_socket` on bones, as claimed.
- **Records:** `FINDINGS.md` and `NATIVE_NEEDS.md` hold no local paths, personal names or process words (searched). `TRY_ME.md` holds the work-folder path, which is allowed. NATIVE_NEEDS marks its sizes as estimates. The "not checked" list is honest: no window, no Vulkan, no build step. Missing from NATIVE_NEEDS: the weak-reference resolver (above). The shelf already applies its own drag threshold and shows the dragged item as active (`on_drag_start`), so those need nothing native.

## 6. Patch (`review/code_patch/7178_review.diff`, applied to the copy in `review/code_patched/code/`)

Each change is marked `REVIEW PATCH`:

| # | Change | Test on the copy | Before | After |
|---|---|---|---|---|
| 1 | `place()` passes `max_dist=1.0e7` | `r6_ortho_origin_patched.json` | operator `place()` in ortho: miss in 5 of 5 | ok in 5 of 5 |
| 2 | enum items get the C numbers (2, 1, 3, 4, 100), default LOCAL | `r3_module_patched.json` | CUSTOM read as `''`, resolve fails | all five read back right, CUSTOM resolves `Part Arm` |
| 3 | `modal` wrapped: on an exception end the session, report, CANCELLED; `invoke` runs the first update before adding the modal handler and cleans up on error | `r3_module_patched.json` | handlers 1→1 (modal), 0→1 (invoke) | 1→0, 0→0, returns CANCELLED |
| 4 | `pick_body` counts vertices with `getattr(..., "vertices", ())` | `r3b_nonmesh_patched.json` | bevelled curve: AttributeError | state ok, body chosen, shoulder 0.2 mm |
| 5 | `view3d_under_mouse` skips points inside a visible non-WINDOW region of the area | `r7_region_lookup_patched.json` | 5 of 5 overlap regions count as viewport | 0 of 5; viewport centre still found |
| 6 | markers store `bfa_marker_name`; the line drawing reads it | `r3_module_patched.json` | 1 polyline for 2 sets | 2 |
| 7 | `DropSession.end` removes the handler only if still registered | `r3_module_patched.json` | ValueError after unregister | no error |

No regression on the normal event paths (`r3c_modal_paths_patched.json` equals the original). `placement.py` changes only for non-mesh objects; mesh numbers are unchanged by construction (reading). The patch was not tried in a window. Patch 5 treats a region of 1 px or less as hidden; that is not checked live.

## 7. Not checked

- Anything in a window: the real drag start and event value, the cursor, the preview on OpenGL and Vulkan, `POLYLINE_UNIFORM_COLOR`, the shelf picture, quad view, and the patched copy live.
- Whether `context.asset` is really missing during a drag (change 5, inferred from the source).
- Whether the shelf lists the part twice under "All" (local and Rig Parts).
- The Essentials routes and a real `AssetRepresentation` in `asset_poll`.
- The defect 1 matrices were built from the source formulas, not read from a live RegionView3D.
- The launcher's first-run preference save and splash under `--factory-startup`.
- Plain Blender: the task did not ask for it.
- The build step (not built by the builder).
- Cost of the persistent handler in big scenes.
- The sibling's `arm_noscript.blend` was being rewritten by its own task during this review. The socket numbers are for the version read at the time.

## 8. Files written (all under `review/`)

- `REVIEW.md`; `code_patch/7178_review.diff`; `code_patched/code/{bfa_rig_drop.py, placement.py}`.
- `scripts/`:
  - `run.sh` (headless runner), `rv_common.py` (own pixel camera, views, inside test, joint reader).
  - `r0_inventory.py`, `r1_placement.py`, `r1b_other_bodies.py`, `r2_sculpt.py`, `r3_module.py`, `r3b_nonmesh.py`, `r3c_modal_paths.py`, `r4_socket.py`, `r5_launch_wrap.py`, `r5_launcher_dryrun.ps1`, `r6_ortho_origin.py`, `r7_region_lookup.py`.
  - `show_r1.py` and `summarise_r1.py` (plain Python tables).
- `results/`:
  - `r0_*.json`, `r1_light.json`, `r1_heavy.json`, `r1b_body_*.json` (4), `r2_sculpt_lo.json`, `r2_sculpt_hi.json`.
  - `r3_module_{original,patched}.json`, `r3b_nonmesh{,_patched}.json`, `r3c_modal_paths_{original,patched}.json`, `r4_socket.json`.
  - `r5_launch_*.json` (5), `r5_launcher_dryrun.json`, `r6_ortho_origin{,_patched}.json`, `r7_region_lookup_{original,patched}.json`.
- `logs/`: one log per run, plus `launch_user_*.log` written by the launcher's Python during R5.
- `launch_sim/`: copies of `launch_user.py`, `bfa_rig_drop.py`, `placement.py` and `rig_parts.blend`, used to simulate a missing sibling file.
