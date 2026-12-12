# 🎨 Image Editor paint layers: spike findings

10 December 2026. Branch `paint-2027-spike-image-editor-layers`, from `master` at `daac4b00d94`.
Tests the plan in `_misc/paint-01-image-editor-layers-and-paint-over.md` against Blender's texture
rework, with three prototypes. Each prototype was built by one agent and reviewed twice by another.

## 🔭 Overview

Blender is rebuilding how images hold texture channels and where renders are shown. That work does
not give artists a 2D painting space, so our plan still has its place, and it fits beside theirs.
The prototypes show the core of our plan works: a brush can paint on one layer of a stack at full
speed, the file opens intact in plain Blender, and paint goes back over a render exactly. They also
show three things the plan had wrong or had not seen, all about how fragile an unsaved picture is
inside Blender. The recommendation is to go ahead, with three changes to the design.

## 🧑‍🎨 What we learned, in plain terms

### 🤝 Does Blender's work collide with ours?

No. Their "layer" is a named set of channels in one image (Base Color, Roughness, a render pass).
Ours is a sheet in a stack with opacity, a blend mode and a position.

| | Blender (PR 167202, #159191, #155954) | Our plan |
|---|---|---|
| 🎯 For | PBR materials, baked from shader nodes | Paint-overs, photo bashing, billboards, quick 2D work |
| 🧱 "Layer" | Channels and passes of one image | Sheets in a stack |
| 🖼️ The render | Moves to its own "Render Viewer", no painting there | Copied into a normal picture you paint over |

- ➕ Their change gives us one clean place to hook the brush (`ED_space_image()`).
- ⚠️ The word "layer" will mean two things in the same header. We need our own clear wording.
- 🚧 Their PR is still disputed by the compositor team, so details will move.

### ✅ What works

| | Result |
|---|---|
| 🖌️ Paint on one layer, see the whole picture | Works natively. Small brush on 30 layers at 4K: about 0.2 ms extra per dab |
| 🤝 Plain Blender compatibility | A layered file went through vanilla 5.2.3 (open, purge, save) and came back exact |
| 🔁 Paint back over the render | Pixel exact, and still there after the lighting changes |
| 🎥 Layers as planes in front of the camera | Fill the frame exactly for every lens, aspect and camera scale tried |
| 💾 OpenRaster (.ora) export and import | Correct by an independent decoder. Not yet opened in Krita |
| 🪟 Layers panel like Grease Pencil | Same skeleton, identical in View and Paint mode |

### ❗ What the plan had wrong

1. **🖼️ The editor cannot simply show the finished picture.** The finished picture leaves out
   reference layers by design, so the render under a paint-over would be invisible while painting.
   The editor has to draw the stack itself. This also gives the "same in View and Paint mode" rule
   for free.
2. **↩️ "Undo comes for free" is only true for brush strokes.** Undo of add, delete, merge and
   duplicate lost pictures in the prototype. Blender also throws away unsaved pixels when a
   picture's colour space or fill colour is touched, on reload, and when undoing past its creation.
   Layer operations must record their own undo steps, and layers must never depend on unsaved
   "generated" pixels.
3. **🐢 An add-on cannot carry this.** Blending layers in Python takes 2 to 20 seconds at 4K. The
   painting core is native or it does not exist.

### 🧭 Recommendation

Go ahead. Keep "a layer is an ordinary image" (it is what makes plain Blender compatibility work),
and change three things:

1. Draw the stack in the editor on the GPU. The flat picture becomes an output, updated after.
2. Every layer operation is its own step in the paint undo system, holding the pixels it needs.
3. A real layer tree in C++ for the panel, like Grease Pencil's, so drag to reorder and groups work.

## 🔧 Technical details

### Upstream

- PR 167202 (`blender/pr-167202`, 14 commits by Brecht Van Lommel, not merged): Render Result and
  Viewer Node become runtime images owned by the scene, shown in a "Render Viewer" sub-type of the
  Image Editor. Paint mode is switched off there. `bpy.data.images["Render Result"]` stays as a
  compatibility lookup. A trial merge into `master` adds 4 conflicts (`space_image.py`,
  `rna_space.cc`, two icon lists). Our 2D paint edits conflict on the three `sima->image` lines,
  already avoided by calling `ED_space_image(sima)`.
- #159191: runtime `ImageLayer` / `ImagePass` on Image, per-pass and bundle sockets on the Image
  Texture node, `<LAYER>` / `<PASS>` file tokens, layer and pass edit operators, channel packing.
  No order, opacity, blend or transform. A later option for us: store paint layers as passes of
  one image to cut datablock clutter, once that exists.

### Native prototype (`cpp/`, 6 upstream files, +89 / -3 lines, 2 new files)

Live strokes, simulated events, 4K, 300 moves per stroke, confirmed by the reviewer:

| | Plain | 10 layers | 30 layers |
|---|---|---|---|
| float, 50 px radius | 40 ms | 56 ms | 82 ms |
| float, 500 px radius | 316 ms | 449 ms | 615 ms |

- 500 px on 30 layers is 15 to 17 ms of blending per redraw on a 16-core CPU. A below/above cache
  is needed for big brushes on tall stacks. Whole-picture re-blend (opacity change) is about 250 ms
  at 4K with 30 float layers.
- Undo of strokes restores layer and flat exactly. Undo on unrelated images costs nothing extra.
- Open defects: non-mix blend modes clamp to 0..1, which is wrong for scene-linear paint-overs
  (multiply over a 6.0 highlight gives 0.5, should be 3.0). A flat whose buffer was freed (colour
  space change, reload) is never re-blended. 3D viewport texture paint and the Image menu operators
  still write the flat directly. The reference test for blend modes is a transcription of the code.
- Unmeasured: tablet event rates, 8K, GPU upload, a 3D view showing the flat, slower CPUs.

### Pixel lifetime (both builds, so upstream behaviour)

| Action on an unpacked generated image | Result |
|---|---|
| Write `colorspace_settings.name`, even the same value | Pixels dropped at once or on next undo |
| Write `generated_color` before the pixels | Pixels dropped on next undo |
| Undo past the image's creation, then redo | Black, unless it was painted with a real stroke |
| `Image.copy()` while dirty | Copy is black |
| Save without packing | Pixels lost |
| Packed, then painted, then colour space or alpha mode changed | Reverts to the packed copy |

Safe: strokes mixed with ordinary undo steps (8 strokes and 8 steps, full walk back and forward),
history jumps, save then undo, packing, resize.

### Round trip (`py_roundtrip/`)

- `Render Result.pixels` is empty. The working route is a multilayer EXR and the view layer's
  Combined pass. Native code should read the pass directly.
- The clean way back is an entry in `scene.compositor_effects`. `compositing_node_group` is
  deprecated. Float buffers are premultiplied, so Alpha Over runs with Straight Alpha off.
- Open defects: `generated_color` write makes undo drop the paint. The editor shows the empty
  flat. Only view layer 0 is read, with a silent fallback to the composited picture. Camera planes
  ignore layer opacity and blend mode. Multiview renders raise an error.
- Depth bias is exponential: bias -1 gives geometric spacing, +1 its mirror, 0 even.

### Layer stack (`py_layers/`)

- Rules that hold: the flat keeps a fake user, float layers use premultiplied alpha, layers are
  packed before save (about 1 s per dirty 4K layer, 308 MB for ten), deleting a layer never deletes
  a shared image, linked stacks are read only, copying a stack must clone its layers.
- Ten 4K layers are ten datablocks. Custom-property groups cannot be drawn in a list, so the
  prototype mirrors them into a collection with a timer. The real panel needs an RNA view.
- Missing against the Grease Pencil panel: tree view (drag, groups), isolate buttons, sub-panels,
  thumbnails, animatable opacity.

### Not tested
- A pixel comparison of the compositor cage with ours (compared by eye, two screenshots).
- The reviewer's repro of removing the flat during a drag ends in an `ed.undo` poll failure in the new build only because that script made no earlier undo push (nothing to undo to); no crash.
- Scale with Shift or from an edge handle; the bottom left and top right corners are tested.
- A float layer in a byte painting (Apply refuses mixed types; the message is not tested).
- UDIM images, linked images, several Image Editors on the same image, two windows.
- The sidebar sub-panel and tool shelf buttons by a real click (they are drawn; only the tool settings Apply button is clicked).
- Property fields edited in Edit Mode: not undone by Ctrl+Z (Blender behaviour for non-mesh properties in Edit Mode); not changed.
- Cost of the gizmo poll: it reads the stack on every event of the region (not measured with hundreds of layers).

## Layer transform, round 2 (non-uniform scale, live 3D / compositor, 2D cursor, aspect of added images)

Built on the same branch. Format: FORMAT.md v1.4. The second part (B, rest of C, gizmo toggles, Auto Apply) is further down.

### What was built
- **A, non-uniform scale.** Optional layer key `scale_y` (absent = `scale`), scale in the layer's own axes (scale, rotate, offset).
  Stack `version` 3 when any layer has `scale_y` != `scale` (builds that read only 1 and 2 then treat the image as plain instead of
  flattening the Y scale). Honoured by the GPU drawing (the matrix swap of scale and rotation is the whole change), the CPU flatten,
  Apply, signature hashes, RNA (`BfaPaintLayer.scale` is now a 2 float vector; `image.bfa_layer_set` has `scale` + `scale_y`),
  Fit / Fill (aspect kept, make the layer uniform), new **Stretch** mode, Flip (unchanged: a flip about the canvas axes leaves the
  per-axis scales alone), ORA export, numpy references. Cage: flag `SCALE` (like the stencil and mask cages, not `SCALE_UNIFORM` like the
  compositor Transform node cage): corner handles scale both axes, edge handles one axis (the edge handles are hit-testable but not drawn, as
  in the mask cage, which draws corners only), the opposite edge or corner stays, Shift = uniform for the drag.
- **C, 2D cursor (part).** Layer to Cursor and Cursor to Layer (`image.bfa_layer_to_cursor`, `image.bfa_layer_cursor_to_layer`, in the layer
  menu and the tool shelf, one undo step for the first, none for the second like UV cursor moves). The 2D cursor is drawn in View mode of a
  layered image (not in Paint mode, it would fight the brush cursor). It is placed with the same tools as in UV mode (Cursor tool /
  `image.cursor_set`); not tested here. NOT done: pivot "2D Cursor" for rotate / scale (the cage pivots about the layer centre; a cursor pivot
  needs B).
- **D, live in 3D and compositor.** Planes (both methods): the layer's plane material gets three Mapping nodes after a UV Map node
  (placement written from FORMAT.md), clip extension, so the plane keeps its depth; removed again when the placement is identity. By Depth:
  rotation + offset = a Transform node per layer; any scale = a baked canvas size image `.<flat>.placed.Lxxx` (the compositor Scale node
  changes the domain of its image and the Z Combine takes its size from it: the whole scene shifted by 48 px, measured). Send to Camera, the
  compositor effect and the splice show the flat picture, which the native flatten already places; nothing to do, checked by pixels. ORA
  export bakes placed layers to canvas size pixels (numpy, `stack.place_on_canvas`), scene data unchanged. The sync signature includes
  offset, scale, scale_y, rotation.
- **E, added images keep their aspect.** `bfa_layer_new_from_image` (drop, Add Image as Layer, add-on, ORA drop) no longer resamples with
  nearest neighbour to the canvas size: the layer image keeps its size, is centred by the offset and scaled down uniformly only if larger than the
  canvas. Side effect: a smaller or larger picture is a placed layer, so painting on it needs Apply Transform first. Also fixed: Duplicate of a
  layer of another size failed ("The sizes differ", exposed by this change).

### B, Move / Rotate / Scale / Transform through the real transform system (second part of round 2, corrected after the review)
Design: a `TransConvertTypeInfo` `TransConvertType_BfaImageLayer` in the new BFA-only file `transform_convert_bfa_image_layer.cc`, modelled on the Sequencer
preview one. Three control points per layer (centre, two points one unit along the layer's own axes); the result is read back: translation from the centre
point, scale from the lengths of the control vectors, rotation from the transform value (sign flipped: the 2D transform value is positive clockwise). That gives
`transform.translate / rotate / resize`, X / Y constraints, typed values (UV units: 0.1 = a tenth of the canvas width), Esc / right click, pivots and the gizmo2d
groups with no own code. Transform space is UV space (canvas pixels / canvas size times `t->aspect`).
- **Chosen only when it is meant**: `layer_transform_context` is true in View or Paint mode of a layered image, but not in UV or mask mode, not for a plain image
  and not with a paint curve brush (a curve brush edits its own curve with the same operators). `convert_type_get` also skips it when `CTX_MASK` /
  `CTX_PAINT_CURVE` is set. A transform in View / Paint mode never moves UVs (tested with a mesh in Edit Mode). Found while testing: with a paint curve brush and NO paint
  curve, upstream `createTransPaintCurveVerts` dereferences a null curve and crashes on any image (`transform.translate` from a script); the layer code used to hide
  that by pre-empting it. Upstream bug, not touched.
- **Modes**: only translate, rotate and resize act on a layer. Mirror, shear, push / pull, to sphere, align ... are refused with a warning (tested: CANCELLED, layer
  unchanged). A zero or negative resize factor (drag through the pivot, typed -1) does not move the layer: it keeps its last valid size and says so (a mirror is
  Flip). Chosen over "map -1 to Flip" because it is predictable and needs no extra state.
- **Constrained scale on a rotated layer acts on the CANVAS axes** through the two control vectors and changes BOTH stored scales: scale X 1.5 on a layer rotated 0.35 gives
  (1.1601, 0.5355) from (0.8, 0.5). It is not a shear and not a scale in the layer's own axes. The test for this value is self-consistency with the formula
  (there is no independent reference for the approximation).
- **Undo**, two paths. Object Mode: the transform starts a layer undo step (`layer_transform_undo_begin`, a `step_init`) that the generic undo push of the finished operator
  completes, followed by the memfile step as for every layer operation. It starts the step only when that push will happen (`wm->op_undo_depth`: an exec runs at 1, a modal
  finish at 0, a script call with `undo=False` or a nested call is above); otherwise nothing is pushed. A safety net pushes a step that is still open at the next layer
  poll. Edit Mode (any non-object mode): the memfile step cannot be used (landing on it by undo or redo drops the object out of Edit Mode, review finding), so the layer step
  keeps the stack description (the `bfa_paint` group) before and after plus its pixel records, restores them itself, is marked `skip`, and is followed by a step of the undo type
  the context picks (the edit mesh step), which keeps the edit mesh undo chain intact. Only for operations that rewrite existing images in place; an operation that creates or
  frees image datablocks (new layer, delete, duplicate, Apply with a size change, Auto Apply of a picture of another size ...) still needs the memfile and still drops
  the mode in Edit Mode. Tested with a mesh operation interleaved, undo AND redo, mode asserted (tests `layer_transform_fixes` case 6 and the reviewer's `e2` / `e3`).
- Version rule: the RNA `scale` setter now keeps `version` in step (3 non-uniform, 2 groups, 1), through `sync_stack_version`; the transform write goes through the setter.
- Tools: Move, Rotate, Scale and Transform live in the BFA-only module `bl_ui/bfa_image_layer_tools.py`; `space_toolsystem_toolbar.py` imports it with one marked line and lists it in 'VIEW' and 'PAINT'.
  The list item is a function of the context, so the tools are offered only for a layered image (not with a curve brush). There is ONE Transform tool with ONE cage now (the compositor style cage
  of `image_bfa_layer_gizmo.cc`); the gizmo2d "Transform" tool and the separate "Transform Layer" are gone. Keys W / E / R and Alt+RMB go through BFA operators with a poll
  (`image.bfa_layer_tool_set`, `image.bfa_cursor_set`) that fails everywhere else, so on a plain image, in UV or mask editing and with a curve brush the keys are not used by them (reviewer's `keys.py`, `keys2.py`).

### Orientation Local / Global (round 2d)
Stored per image as the key `orientation` of the `bfa_paint` group (RNA `Image.bfa_layers.orientation`, Local default = key absent; no DNA). A dropdown with the orientation icons is the first item of the tool header row of all four tools.
- Local (default): the cage follows the layer and its handles scale along the layer's own axes (true stretch of `scale` / `scale_y`, the opposite edge stays); Move arrows and Scale boxes are drawn along the layer's axes (the
  gizmo2d groups already supported a rotation for the sequencer: one call each into a BFA helper); a constrained modal transform follows it, and a constrained scale changes ONLY that one stored scale.
- Global: the cage is the axis aligned box around the layer; its handles apply an affine map of the canvas to the layer as it was at the start of the drag (centre through the map, the two axes through its linear part,
  the lengths scale the two stored scales). Scaling a rotated layer along the canvas axes therefore changes BOTH stored scales (control vector approximation, not a shear); this is the only place that limit remains.
- Mechanism: the default orientation of a layer transform is the image's setting (`orient_type_scene`, 3 lines in `initTransInfo`); `transform_orientation_matrix_get` returns the layer rotation for Local (1 hunk); X / Y keys cycle the
  orientation like the sequencer preview does (1 condition in `transform.cc`): first press = the image's orientation, second press = the other, third = none.
- Tested with real events (View mode, layer rotated 0.35 rad, scale (0.8, 0.5)): arrows point at 0.351 / -0.001 rad; arrow drags move exactly along the axis (across 0.000 px, along = mouse travel 10.28 / 10.15 px); Local scale box
  changes only X (0.8000 -> 1.0760, factor 1.345, mouse ratio 1.353, Y 0.5000, centre fixed 0.000); Global scale box changes both (formula 1.0546 / 0.5240, measured 1.0493 / 0.5234); typed S X 2 gives (1.6000, 0.5000) in Local and
  (1.5278, 0.5815) in Global; Local cage top edge: only Y changes (48.00 -> 54.16 px, expected 54.64 from the mouse), bottom edge moved 0.000 px; Global cage: centre (94.00, 71.19) vs expected (94.00, 71.34), bottom of the box
  moved 1.43 px of 83.7 (the sheared parallelogram is approximated by a rectangle); every drag is one user undo step. Screenshots `tmp_xform2\shots\orient_cage_local.png`, `orient_cage_global.png`,
  `tools_orient_{move,scale}_{local,global}_b_*.png`.

### C, 2D cursor
Why the user did not see it in the first build: View mode drew it, Paint mode (the demo's state) did not, and nothing in the UI showed it was there (no panel, no menu). Now: for a layered image the cursor is drawn in View AND Paint mode whenever the
Image Editor's Overlays toggle is on (the rule UV mode uses: there is no separate cursor overlay setting in the UV popover, the master Overlays toggle decides). The sidebar "2D Cursor" panel (View tab, location X / Y) is the existing
`IMAGE_PT_uv_cursor` with its poll widened for a layered image in View / Paint mode (6 lines); the header pivot menu is shown there too. Cursor menu entries: Layers menu and tool shelf: Layer to Cursor, Cursor to Layer, Cursor to
Canvas Center, Cursor to Origin (`image.bfa_cursor_to_canvas`); the UV snap menu `IMAGE_MT_uvs_snap` is UV only and was not widened. The cursor is placed with Alt+RMB (`image.bfa_cursor_set`, View mode only; Paint mode keeps Alt+RMB for the brush
stencil, use the panel there). Pivot "2D Cursor" works for Rotate and Scale (tested: 90 degrees about the cursor and scale 2 about it, to 0.00 px; typed location in the panel moves the drawn cursor: 121 changed pixels centred at
(1019.6, 514.4), expected (1019.5, 514.0); the pivot then uses it). The panel poll is True for a layered image in View mode and False for a plain image outside UV mode (the panel was not rendered in a screenshot, only its poll
and the Tool tab were). Pixel aspect other than 1: the transform space is the display-isotropic UV space, so a rotation about the cursor is rigid on screen but not in pixel space (distance 44.05 -> 69.43 px for aspect 2:1,
reviewer's `e4`); documented limit.

### Gizmo visibility follows the header
The cage group and the layer gizmo2d groups obey the header's existing `show_gizmo` toggle only (no DNA or RNA entry was added: the first version's `SI_GIZMO_HIDE_TOOL` is gone).
The check is applied only to the layer case; the UV and mask gizmo2d groups are unchanged. For an upstream report: the UV gizmo2d groups ignore `show_gizmo` in the poll (they are only not
drawn, an invisible handle can still be hit). Tested: off = no gizmo pixels, a diagonal drag on the arrow's place moves X and Y (no handle hit), the cage tool is selected once and its centre handle
cannot be dragged with the toggle off and can again with it on (no tool re-selected).

### Auto Apply (cage and transform tools)
Checkbox "Auto Apply" (left of its label) in the tool settings of Move, Rotate, Scale, Transform and Transform Layer, default off. Stored per image as the key `auto_apply` of the `bfa_paint`
group (native RNA `Image.bfa_layers.auto_apply`, no DNA, no add-on, survives save and load and the native rewrite, absent = off). A finished transform runs `apply_core` (the code of Apply Transform,
copy on write for a shared layer image) and records it in the same undo step. A refused apply (a byte layer in a float painting) keeps the transform and shows a warning; converting the layer as Add
Layer does was not done. An added picture of another size is applied at once when it is on (Add Image as Layer / drop); with it off the placement stays and painting is refused until Apply
Transform. Merge Down applies placed layers first (same undo step). Tested (cage and modal, byte and float): off unchanged; on = identity transform, canvas size layer, picture equal to the picture of
the same drag without it (0.0000, tolerance 2/255), one Ctrl+Z restores values and pixels, Esc applies nothing, shared layer image untouched in the copy.

### Review fixes (round 2c): before -> after
1. open undo step after a script `transform.translate` (`undo=False`): layer operators refused ("Finish the transform first"), next unrelated push became "Move Layer" -> no step is started, layer operators
   work, the next push is its own step (`layer_transform_fixes` 1, reviewer `e1` S1).
2. RNA scale setter left `version` 1 with `scale_y` -> 3 / 1 follows (case 2).
3. layer transform pre-empted paint curve editing, rotate about the cursor flung the layer to (89312, 213509) -> never chosen with a curve brush or in mask / UV mode (case 4); the Alt+RMB cursor side effect
   is gone (own operator, upstream `uv.cursor_set` poll restored).
4. Edit Mode: undo / redo onto a layer step dropped the mesh to Object Mode -> mode stays EDIT (case 6, `e2` EW walk 0 bad, `e3`).
5. Auto Apply needed the add-on and acted when the add-on was off -> native image property, off unless set; refusal reported (case 5).
6. other transform modes and a negative resize -> refused / no jump (case 3, `e2` M).
7. cursor pivot offered in Paint mode -> falls back to the bounding box centre (case 7).
8. By Depth bake: re-baked per drag step, images never removed -> at most one bake per settle (0.6 s), baked images keyed by the layer's image, removed on remove / unscale / delete (x1). The cost of one bake is NOT
   reduced: 1 to 5.5 s at 2K / 4K (`p1_place_cost.py`), only no longer per step.
9. pixel aspect: documented (see C).
10. Merge Down with a placed layer applies it first; Auto Apply on add; stale texts fixed (ops.py, stack.py).

### Footprint (upstream files, what a merger sees)
No DNA, enum or RNA change remains outside the BFA files (the image_edit.cc poll hunk, the `SI_GIZMO_HIDE_TOOL` bit and `show_gizmo_tool` of the first version are gone). Upstream files touched in round 2 (all hunks marked):
`image_drawing_mode_layers.cc` 2 hunks (about 12 lines), `overlay_cursor.hh` 2 hunks (8 + 6 lines), `transform_convert.cc` include + 2 hunks (8 + 4 lines), `transform_convert.hh` 4 lines, `transform/CMakeLists.txt` 1 line,
`transform_gizmo_2d.cc` include + 7 hunks (7 + 5 + 5 + 5 + 9 + 4 + 4 lines: poll, orientation, rotation, refresh, arrow draw, pivot, bounds; each a call into a BFA helper), `transform_generics.cc` include + 1 hunk (9 lines),
`transform_orientations.cc` include + 1 hunk (7 lines), `transform.cc` 1 hunk (4 lines), `space_toolsystem_toolbar.py` 3 hunks (3 + 3 + 3 lines: the import and the two list entries), `space_image.py` 2 hunks (6 + 6 lines: the pivot menu and the
cursor panel poll), `scripts/presets/keyconfig/Bforartists.py` and `-macOS.py` 1 hunk each (10 lines), `bl_operators/image.py` 1 BFA block (31 lines, the W / E / R operator).

BFA-only files changed: `image_bfa_layers.cc` (reader, writer, signature, sampling matrix, version 3), `image_bfa_layer_ops.cc` (set, apply, clear,
fit/stretch, add from image, duplicate, snap operators), `image_bfa_layer_gizmo.cc`, `ED_image_bfa_layers.hh`, `rna_image_bfa_layers.inc`.

### Tests (all printed from the logs in `D:\bfa_wt\paint-spike\tmp_xform2\`)
- `test_layer_transform` 299 pass 0 fail (byte and float): five non-uniform Apply cases incl. rotation, Stretch, Fit on a non-uniform layer, format
  cases (old file without `scale_y`, version 3 and back to 1, bad `scale_y`), added images of three aspects (size, exact pixels, offset, scale, picture).
- `test_layer_gizmo` 80 pass 0 fail: edge handle changes only one axis (Y 0.800 -> 1.0038, expected 1.0021), the opposite edge stays (0.000 px), corner
  without Shift changes X by 29 % and Y by 3.4 % (press point not exactly on the corner), one undo step, cage line on the drawn layer edge. Shift =
  uniform is only checked to 8 %: the simulated Shift did not reach every modal event (0.923 / 0.961 measured, once it passed exactly), so it is NOT
  proven exact. Picture: `shots\round2_cage_rotated_nonuniform_x1.03_y0.83.png` (the cage follows the rotated, wider than tall layer).
- `x1_transform_3d` 19 pass: planes before Apply vs after Apply max 0.0078 (tol 0.06; both methods), live update unchanged on re-set, not a no-op
  (max 5.0), By Depth before vs after Apply max 0.0000 (baked) and mean 0.00002 (Transform node, outline band excluded), flat vs numpy placement 0.0000,
  ORA PNG vs numpy 0.0020 (8 bit).
- Existing suites: `proto/run_all.sh` all pass (flatten_vs_gpu 169/0 each type after parking the 2D cursor off screen in the harnesses; it was drawn in
  View mode and counted as a difference), `py_roundtrip` r1 r2 r3 t1 t4 t5 t5b t6 t7 t8 t9 t11 no fail, `run_repro` g1..g5 no fail, `run_gui` r6 and r7
  pass. r4_gui prints nothing (hangs until the timeout) and r8 dies in `make_scene` (`bpy.context.object`) with the previous exe as well: not
  caused by this round.

### Stand-in icons
`PIVOT_CURSOR` (Layer to Cursor), `CURSOR` (Cursor to Layer), `FULLSCREEN_EXIT` (Stretch to Canvas). No drawn icons.

### Not tested
- Dragging the "Transform" (gizmo2d cage) tool's handles (the tool is in the list and draws; only arrows, ring and scale boxes of Move / Rotate / Scale and the cage tool were dragged). Paint mode with the new tools (only View mode was run). Local orientation.
- Old build reading a version 3 file (only the version rule is tested, not an old exe; `bin_snapshot` is a build from before this round and could be used).
- Camera background with a transformed layer was not rendered (it shows the flat, the flat equals the numpy placement); no screenshot of planes in the 3D viewport and no
  screenshot of the UV editor gizmo comparison.
- Compositor By Depth in the realtime viewport compositor (F12 path only). Cycles. Baking cost of a scaled layer in By Depth at 4K (numpy, not measured).
- Non-uniform scale with pixel aspect other than 1.

## Interface round (12 December 2026): the layer controls where the user looks for them, one pull flow

The maintainer's hands-on list (points 5 to 16) was built on top of the transform round. Nothing in the data format or DNA changed. Everything
is Python in the two prototype add-ons, three small BFA-only built-in Python files, one 34-line hunk set in `space_image.py` and three
small additions to the BFA-only native file `image_bfa_layer_ops.cc`.

### What moved where (before -> after)

| Operator | Before | After |
|---|---|---|
| New Layer, Delete, New Group, Move up / down | sidebar Layers panel and header popover, button column | unchanged, and New Layer / Delete / New Group / Duplicate / Delete / Merge Down also in the header menu **Layer** and the tool shelf tab **Layer** |
| Duplicate Layer, Merge Down | only in the specials dropdown (small arrow) | **buttons** in the column next to the list (sidebar and header popover), still also in the dropdown, in the Layer menu and the shelf |
| Specials dropdown (small arrow) | Duplicate, Merge Down, all transform and snap operators, Add Image as Layer, Flatten, Export / Import OpenRaster | only what the Grease Pencil layer dropdown keeps that this stack has: Move to Top, Move to Bottom, Duplicate Layer, Merge Down |
| Apply / Clear Transform, Fit, Fill, Stretch, Center, Flip H / V | specials dropdown, sidebar sub-panel Transform, tool shelf panel "Layer Transform" in the tab "Paint Over" | Layer menu > **Transform** sub-menu, tool shelf tab **Layer** panel Transform, and the same panel in the **Tools** tab below the Move / Rotate / Scale tools (point 6); the sidebar sub-panel Transform keeps only the four values |
| Layer to Cursor, Cursor to Layer, Cursor to Canvas Center / Origin | specials dropdown, shelf "Layer Transform" | Layer menu > **Snap** sub-menu, shelf tab Layer panel Snap |
| Add Image as Layer | specials dropdown | Layer menu, shelf panel Layer |
| Flatten to Image | specials dropdown | **Image** menu (after Transform) |
| Convert to Layered Image | sidebar / popover button | Image menu, Layer menu and shelf panel Layer (for an image without layers), sidebar / popover button as before |
| Export OpenRaster / Import OpenRaster | specials dropdown (Import also at the end of the Image menu) | Image menu: Import right below Open, Export right below Save a Copy |
| Open of an `.ora` file | not possible from Open (drag and drop only) | Image > Open is `bfa_pl.open_image`: image files as before and `.ora` files, opened as a layered image |
| New Layered | not there (checkbox in the New Image dialog) | Image menu, directly above New: opens the New Image dialog with Layered on |
| Layers dropdown (layer tree, blend, opacity) | after Options, far right | header **centre**, like the Grease Pencil layer dropdown of the 3D View (View and Paint mode) |
| Paint Over menu | header menu "Paint Over": From 3D, New Painting, Into Current Painting, Back to 3D | header menu **Layer** (renamed), the Paint Over groups From 3D and Back to 3D are its last two groups; the two Painting variant groups are gone |
| Paint Over tool shelf tab | tab "Paint Over": From 3D (+ dropdown with the variants), Back to 3D, Layer Transform | tab **Layer**: Layer, Transform, Snap, From 3D, Back to 3D (the order and grouping of the Layer menu); no "Paint Over" tab |
| Show in 3D toggle + popover | after Options (far right), checkboxes | next to the overlay controls, **Options stays the last item** (point 5); the popover has the three send **icon buttons** (pressed = sent, click again = remove) and below them, per target that is on, a plain label with indented property rows |
| Paint Over settings (properties) | only in the popover | popover (shorthand) and the sidebar tab Layers > panel **Paint Over**: the properties only, always shown, greyed while their target is off |
| Toggle with nothing sent | greyed, no-op | sends Layers to Planes first (planes appear in the 3D View), then shows / hides |

Wording table (menu = shelf = popover = tooltip): From 3D: **Pull Render, Pull Composite, Pull Viewport, Refresh Render**. Back to 3D: **Send to Camera /
Remove from Camera, Send to Compositor / Remove from Compositor, Layers to Planes / Remove Planes** (the pressed form of the same button). Layer
group: **New Layer, New Group, Duplicate Layer, Delete Layer, Merge Down**. Transform: Apply Transform, Clear Transform, Fit to Canvas, Fill Canvas,
Stretch to Canvas, Center on Canvas, Flip Horizontal, Flip Vertical. Snap: Layer to Cursor, Cursor to Layer, Cursor to Canvas Center, Cursor to Origin.
The native operators carry the same names now (the icon-only shelf buttons show their operator name as the tooltip): `get_name` callbacks give Fit /
Fill / Stretch / Center, Flip H / V and the two cursor snaps one tooltip each.

### Hook slots (how the add-on code reaches positions that `append` cannot)

BFA-only file `scripts/startup/bl_ui/bfa_image_layers_hooks.py`: named draw slots, empty by default, filled by the add-ons in `register()`, emptied in
`unregister()`. Each is one marked line in `space_image.py`:

| Slot | Built-in place | Filled with |
|---|---|---|
| `editor_menus` | end of `IMAGE_MT_editor_menus.draw` | menu Layer |
| `header_centre` | `IMAGE_HT_header.draw`, before the existing spacer | layer dropdown (draws its own spacer first) |
| `header_overlay` | `IMAGE_HT_header.draw`, after the overlay popover, before Options | Paint Over toggle + popover |
| `image_new` | `IMAGE_MT_image.draw`, above New | New Layered |
| `image_open` (claims) | replaces Open: `if not draw("image_open"): layout.operator("image.open"...)` | Open (`.ora` too) |
| `image_open_end` | below Open | Import OpenRaster |
| `image_save_end` | below Save a Copy | Export OpenRaster |
| `image_edit` | after the Transform sub-menu | Convert to Layered Image or Flatten to Image |

A failing slot function prints its traceback once and is skipped, it cannot break the header. Test: with both add-ons off, `hooks.is_empty()` is true and
the header (View, Paint, no image), the opened Image menu and the shelf are **pixel identical** (max difference 0.000000, 7 pictures) to the same
screens drawn by `bin_snapshot` (the build before this round) (`u3_off_compare.py`, `compare_off.py`).
`bl_ui/bfa_image_layers_shelf.py` (BFA-only) holds the shelf button helpers both add-ons share (copy of the toolsystem helpers plus `depress` and the
test hook `FORCE_COLUMNS`).

### The two bugs of the Paint Over flow, with pixels

**11a Pull Viewport ignored the viewport.** The operator asked `render.opengl(view_context=True)` only when the context area was a 3D View. A button in
the Image Editor never is, so the snapshot always used the scene's own default solid shading. Measured against `render.opengl` run inside the 3D View
(mean colour of the picture): Solid with Flat light and a red single colour 0.576 0.058 0.056 (old pull: 0.220 0.223 0.248, the world colour), Material
Preview 1.33 0.83 0.54 (old: 0.220 ...), Rendered 1.17 0.66 0.35 (old: 0.220 ...): the three modes gave **one** picture, max difference to the truth
up to 4.9. Now `render_pixels.pick_view3d` finds the 3D View and the pull runs in its context: pixel equal (max diff 0.00004 to 0.00013, the float EXR
round trip). Rule for several 3D Views: look in the window of the button first, then other windows; a view in camera view wins, else the largest. A view
that is not in camera view is switched to the camera for the snapshot and put back (the pull is always the camera's framing, it is what the planes and the
compositor use); with no 3D View at all the old scene-settings path is used. Overlays are off (what `render.opengl` does).

**11b planes in Solid mode.** Layers to Planes then Pull Viewport in a Solid view (Color: Material, the default) drew every plane as an opaque grey
rectangle (Solid ignores the alpha of a material): outside the paint the picture changed by 0.26 (the whole scene was covered). Material Preview,
Rendered and F12 were right. Color: Texture draws the picture with its alpha. So Layers to Planes switches every Solid 3D View to Color: Texture,
remembers the old type on the painting (`bfa_solid_prev`) and Remove Planes gives it back. The info report says so. Limits: a Solid view that is
created or switched to Solid later is not switched; Workbench as the render engine was not tested.

| Combination | Result | Evidence (block of paint; outside = scene) |
|---|---|---|
| planes x Render (EEVEE, F12) | works | block 0.2 0.0 0.8 = painted, `r10`: equals flat-over-render, measured max error 0.0005 (limit 0.003) |
| planes x Composite | works | `r10`: equals flat-over-render, measured max error 0.0005 (limit 0.003) |
| planes x Viewport, Material Preview | works | block 0.211 0.011 0.783, outside diff 0.000 |
| planes x Viewport, Rendered | works | block 0.211 0.011 0.783, outside diff 0.000 |
| planes x Viewport, Solid (Color: Material, the default) | **fixed** (was a grey wall) | block 0.208 0.007 0.784 after the switch to Color: Texture, outside diff 0.000 |
| compositor (flat: effect, nodes) x Composite | works | `r10`: equals flat-over-render, measured max error 0.0005 (limit 0.003) |
| compositor By Depth x Composite | works | block 0.2 0.0 0.8; equals the composited F12 (max error 0.00008, limit 0.003) |
| compositor (all) x Render (Combined pass) | works | the Combined pass is before the compositor: no paint in it, by design |
| camera background x Viewport | works | red block of the background image is in the snapshot |
| Cycles, Workbench render engine, Material Preview with a lit plane | not tested | Lite build has no Cycles |

### The redesigned pull (point 11)

One set of operators: **Pull Render, Pull Composite, Pull Viewport** (`bfa_paint.paint_over_render` with `source`, `bfa_paint.paint_over_viewport`; the ids are
unchanged, the labels lost the prefix). No New Painting / Into Current Painting variants, no Shift+click, no dropdown.
- With a layered image shown: the picture is added as a locked **reference layer** on top of the whole stack and an empty **Paint** layer above it that becomes
  active, **one** native call (`image.bfa_layer_new_from_image` got a `paint_layer` option) = **one undo step** (tested: `u2`, `r6`, `r9`, `r10`).
- With a plain image, no image, or another editor (3D header button without an Image Editor showing a layered image): a new layered image is made from the
  picture and shown, one undo step.
- Why no feedback: reference layers are not part of the flat, the planes or the compositor result. `r10` checks for every combination that after the pull the
  paint layer, the stored flat and the plane keys are exactly what they were. The old "does this picture contain the painting, then start a new painting" rule is
  gone; `source_contains_painting` now only adds a note to the report ("covers the layers below it and is not sent back"). Limit: in the editor an opaque pulled
  render hides the layers under it; where a film-transparent render is transparent the paint below shows through a second time.
- The 3D View header "Paint Over" button now pulls into the layered image the Image Editor shows (a new layer), or starts a new layered image.
- After Ctrl+Z the Render Result loses its passes: the next Pull Render falls back to the composited picture with a warning (existing behaviour, tests render
  again).

### Stand-in icons (an icons round follows)
Layered image (header dropdown, New Layered, Convert to Layered Image): `OUTLINER_DATA_GP_LAYER` (wanted: double image stack). Paint Over toggle and the 3D header
button: `RENDERLAYERS` (wanted: the stack plus a brush). Layers to Planes / Remove Planes: `IMAGE_PLANE` (wanted: plane plus the layer symbol, same for
Remove). Also stand-ins from earlier rounds: `CHECKMARK`, `CLEAR`, `ZOOM_ALL`, `FULLSCREEN_ENTER`, `FULLSCREEN_EXIT`, `ALIGN_CENTER`, `PIVOT_CURSOR`, `CURSOR`,
`CURSORTOCENTER`, `ORIGIN_TO_CURSOR`, `FILE_IMAGE` (Add Image as Layer), `IMAGE_RGB_ALPHA` (Flatten), `TRIA_UP_BAR` / `TRIA_DOWN_BAR` (Move to Top / Bottom).

### New and changed UI strings (none is in `locale/po` yet)
Menu / panels: `Layer` (was Paint Over), `New Layer`, `New Group` (native name was "New Layer Group"), `Duplicate Layer` (was "Duplicate Paint Layer"), `Delete Layer` (was
"Delete Paint Layer"), `Merge Down`, `Transform`, `Snap`, `Add Image as Layer`, `From 3D`, `Back to 3D`, `Pull Render`, `Pull Composite`, `Pull Viewport`, `Refresh Render`,
`Send to Camera`, `Remove from Camera`, `Send to Compositor`, `Remove from Compositor`, `Layers to Planes`, `Remove Planes`, `Remove All Paintings from Cameras`, `Apply Transform`,
`Clear Transform`, `Fit to Canvas`, `Fill Canvas`, `Stretch to Canvas`, `Center on Canvas`, `Flip Horizontal`, `Flip Vertical`, `Layer to Cursor`, `Cursor to Layer`, `Cursor to Canvas Center`,
`Cursor to Origin`, `Move to Top`, `Move to Bottom`, `Layer Specials`, `Paint Over` (sidebar panel title and 3D header button), `Camera`, `Compositor`, `Depth`, `Planes`, `Not sent`, `By Depth`,
`Opacity`, `Near`, `Far`, `Bias`, `Follow Camera`, `Shading`, `Blend mode is ignored for:`, `Show Painting in 3D`, `New Layered`, `Open`, `Import OpenRaster`, `Export OpenRaster`,
`Convert to Layered Image`, `Flatten to Image`, `Open or create a layered image to use layers`, `No layered image`, `This image cannot get layers`.
Tooltips: `Pull Render`, `Pull Viewport`, `Show Painting in 3D`, `Paint Over` (3D header), `Open` (`bfa_pl.open_image`), `Move Layer to Top or Bottom`, property `Paint Layer` of
`image.bfa_layer_new_from_image`. Reports: `Added '%s' as a reference layer with an empty Paint layer above it`, `... the picture is %dx%d, the painting %dx%d, so it was resampled
to the painting's size`, `The %s already shows this painting (sent to 3D): it covers the layers below and is not sent back`, `Created the layered image %s`, `Solid 3D Views now use Color:
Texture so the planes show their picture`, `The scene has no camera to place the planes in front of`.

### Upstream files touched, and what a merger needs
| File | This round | Conflict risk |
|---|---|---|
| `scripts/startup/bl_ui/space_image.py` | 8 marked hunks, 34 lines added, 1 line re-indented (`image.open` moved into an `if`): import (+4), New Layered slot (+3), Open (+6), Export slot (+3), `image_edit` slot (+3), header centre (+4), header overlay (+4), editor menus (+3) | medium: `IMAGE_MT_image` and `IMAGE_HT_header` are edited by Blender regularly; if a hunk is lost the add-on silently has no entry at that place, nothing breaks |
| `source/blender/editors/space_image/image_bfa_layer_ops.cc` | BFA-only file: `paint_layer` option (+27), names, `get_name` callbacks (+40) | none (BFA-only) |
| `scripts/startup/bl_ui/bfa_image_layers_hooks.py`, `bfa_image_layers_shelf.py` | new BFA-only files | none |
Earlier rounds' hunks in `space_image.py`, `space_toolsystem_toolbar.py`, `bl_operators/image.py` are untouched.

### Tests of this round (run on the build of this worktree)
- `u1_interface.py` (windowed, **real clicks**): header centre popover opens and a click on a row changes the active layer; Layer menu > Duplicate Layer, one Ctrl+Z; Image > New Layered opens the dialog
  with Layered on and its New Image button creates a layered image; the top-right toggle with nothing sent creates the planes object and the 3D View changes; second click hides, third shows; the popover icon buttons Send to
  Camera and Layers to Planes (on, click again = off); the sidebar Duplicate and Merge Down buttons; the shelf tab Layer. **Operator call, not a click:** `bfa_pl.open_image` on an `.ora` path (the file browser is not clicked).
- `u2_pull_flow.py` (windowed, real 3D View): the viewport pixel equality in three shadings, a view in perspective, two 3D Views, the combination table, one undo step per pull, plain image / no image / layered image.
- `r4_gui`, `r9_paint_over_ux`, `r10_pull_back` rewritten for the new pull (adds a layer pair instead of replacing the reference layer, never feeds back), `test_layer_transform_ui` uses the Layer menu.
- Pictures: `D:\bfa_wt\paint-spike\tmp_ui\shots\` (`h_paint`, `h_view`, `layer_menu`, `image_menu`, `layer_popover`, `paint_over_popover_*`, `shelf_layer_1col` .. `4col`, `sidebar_layers`, `before_toggle_3d`, `after_toggle_3d`, `h3d_gp_draw`, `h3d_texture_paint`).

### Printed summaries of this round's run (all on the build of this worktree, `bfa_build_windows_Lite_x64_vc17_Release`, built 01:45)
`py_roundtrip/run_all.sh` (headless): r1 0 failed (79 pass), r2 0 failed (5), r3 0 failed (18), r5 0 failed (19), r8 0 failed (6), t1 (12 pass), t4 (30), t5 (5), t5b (8), t6 (67), t7 (6),
t8 0 failed (24), t9 0 failed (24), t11 0 failed (11), no fail line in any.
`run_gui.sh`: `r4: 0 failed []` (5 PASS lines, it prints no RESULT line), `r6_undo_buttons_byte: 138 pass, 0 fail`, `r7_watch_3d_byte: 5 pass, 0 fail`, `r9_paint_over_ux_byte: 200 pass, 0 fail`,
`r10_pull_back_byte: 45 pass, 0 fail`, `u1_interface_byte: 23 pass, 0 fail`, `u2_pull_flow_byte: 37 pass, 0 fail`.
`run_repro.sh`: g1 55 pass, g2 13, g3 37, g4 17, g5 8, g6 7, all 0 fail.
`u3_off_compare.py` + `compare_off.py` (add-ons off, new build against `bin_snapshot`): `RESULT SUMMARY off_compare: 0 failed` (7 pictures, max pixel difference 0.000000).
`proto/run_all.sh`: 40 `RESULT SUMMARY` lines (byte and float), all `0 fail` (e.g. `panel_actions_undo_byte: 108 pass, 0 fail`, `flatten_vs_gpu_byte: 169 pass, 0 fail`, `layer_transform_byte: 300 pass, 0 fail`, `layer_gizmo_byte: 80 pass, 0 fail`, `layer_transform_ui_byte: 5 pass, 0 fail`), `test_layer_transform_ui: no Traceback in the console log` twice, and `0 mismatching checks` for the six undo walks (walk / history / save, byte and float).

### Not tested
- The file browser of Image > Open and Import (does the Open dialog list `.ora` files next to the images? `filter_glob="*.ora"` together with `filter_image`: only the operator with a path was called).
- The `template_ID` open button in the header (still `image.open`, so it does not open `.ora`).
- A Solid view that is switched to Solid after the planes were sent; Workbench / Cycles renders; Material Preview with Lit planes.
- Several windows / a second Image Editor on the same image; the header at other window sizes (click positions of `u1` are for 2560 x 1009).
- The shelf tab at 1 / 2 / 3 / 4 columns by pictures only (`shelf_layer_*col.png`), not clicked per button.
- Keymap: none added. Translations: not touched.
