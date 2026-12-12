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

### B, Move / Rotate / Scale / Transform through the real transform system (built, second part of round 2)
Design (chosen because it is the one in the brief and it worked): a `TransConvertTypeInfo` `TransConvertType_BfaImageLayer` in the new file
`source/blender/editors/transform/transform_convert_bfa_image_layer.cc`, modelled on the Sequencer preview one. Each transform has three points
(layer centre, two control points one unit along the layer's own axes), moved by the transform system; the result is read back (translation from the
centre point, scale from the lengths of the control vectors, rotation from the transform value). That gives, with no own code: `transform.translate / rotate /
resize` on the active layer, X / Y constraints, typed values (in UV units, as in UV editing: 0.1 = a tenth of the canvas width), Shift precision, Ctrl snapping,
Esc / right click, pivots (bounding box centre, **2D cursor**: `calculateCenterCursor2D` already multiplies the cursor by the aspect), and the gizmo2d groups
(arrows, ring, scale boxes, cage) through `transform_gizmo_2d.cc` with a layer branch for poll, pivot and bounds. Transform space is the UV space (canvas
pixels / canvas size times `t->aspect`).
- In View / Paint mode of a layered image the layer type is chosen BEFORE the UV type (`convert_type_get`), so a transform there never moves UVs, also not with
  a mesh in Edit Mode (tested: UVs unchanged for a hidden / locked / group / plain image).
- Refusals (hidden, locked, group row, plain image, linked image): a warning, no data, the transform cancels.
- Undo: the transform conversion STARTS a layer undo step (`layer_transform_undo_begin`, a `step_init` of the layer type) and the generic undo push of the
  finished operator completes it, so the step is of the layer type also in Edit Mode (the generic push would pick the edit mesh type). Measured: one transform = the
  same two active undo steps as one layer operator, in Object Mode and in Edit Mode, one Ctrl+Z restores exactly. Cancel pushes nothing. While a transform runs the
  layer operators refuse ("Finish the transform first"). Limit: if an operator that starts a layer step is finished without the generic push (a nested script call),
  the started step stays open: not seen, not guarded.
- Tools: Move, Rotate, Scale and Transform (the gizmo2d cage) in View and Paint mode with the same icons and gizmo groups as UV editing; the round 1 cage tool
  "Transform Layer" stays (its cage is the layer's own rotated rectangle, the gizmo2d cage of "Transform" is the axis aligned box around it: the user can keep both).
  Hotkeys: W / E / R were already W / E / R in the UV Editor keymap; the same three `wm.tool_set_by_id` entries are added to the "Image" keymap (Bforartists.py and
  -macOS.py). No plain W, E or R exists in the Image, Image Generic or Image Paint keymaps (checked by reading, and W / E / R switch the tool in the test), so there is
  no collision. The keys also switch tools on a plain image (the tools then refuse).
- Behaviour on a rotated layer: a constrained scale (X or Y) acts on the canvas axes through the two control vectors (the same approximation as the sequencer preview):
  scale X 1.5 on a layer rotated 0.35 gives (1.1601, 0.5355) from (0.8, 0.5), exactly what the formula predicts, measured; it is not a shear. A real constrained scale
  along the layer's own axes needs "Local" orientation; not tried.
- The sign: a positive typed rotation turns the layer clockwise (the transform system's 2D sign); a counter-clockwise mouse drag on the ring turns it
  counter-clockwise (tested).

### C, 2D cursor (second part)
Pivot "2D Cursor" works for Rotate and Scale (tested: the layer centre turns 90 degrees about the cursor, scale 2 about the cursor, to 0.00 px). The cursor is placed
with Alt+RMB (`uv.cursor_set`, the UV Editor's way; there is no cursor tool in the Image Editor): its poll now allows View mode of a layered image (Paint mode
keeps Alt+RMB for the brush stencil). Tested with a real Alt+RMB event: (100.02, 50.15) for a click at (100, 50).

### Gizmo visibility follows the header
The Image Editor header's gizmo toggle (`show_gizmo`) and a new "Active Tools" entry (`show_gizmo_tool`, new flag bit `SI_GIZMO_HIDE_TOOL`, as the Sequencer has it) hide
the cage group and the gizmo2d groups; the polls return false, so hidden gizmos are also not hit. Tested: off = no gizmo pixels and the diagonal drag on the arrow's place
moves X and Y (no handle hit; with the gizmo on only X moves), the cage's centre handle cannot be dragged; on = back. The gizmo2d branch is not restricted to layers:
the UV and mask gizmos obey the toggles too (they were hit while hidden before).

### Auto Apply (cage and transform tools)
A checkbox "Auto Apply" (left of its label) in the tool settings of Move, Rotate, Scale, Transform and Transform Layer, default off. On: a finished transform
runs the code of Apply Transform (`apply_core`, shared with the operator, so copy on write for a shared layer image) and the apply is recorded in the SAME undo
step. The cage pushes it itself, the modal transform completes the started step (see Undo). Cancel applies nothing. Storage: a Scene property
`bfa_layer_auto_apply` registered by the Layers add-on (`bpy.props`, stored in the scene's system properties, no DNA, survives save and load), read by the C++
as an ID property; Blender stores comparable tool options as operator properties of the tool, but the cage tool has no operator and the option is shared by five
tools, so a scene property is the smaller change. A real implementation should register it natively (RNA) or in `bl_ui`. Tested (cage and modal Move,
byte and float): off = still a transform; on = identity transform, canvas size layer image, the picture equal to the picture of the same drag without Auto Apply
(max 0.0000, tolerance 2/255), one undo step, one Ctrl+Z restores values AND layer pixels and size exactly; Esc applies nothing and pushes nothing; a layer image
shared with an `Image.copy()` keeps its image, pixels and values in the copy.

### Cage Shift
Shift = uniform scale is the behaviour of the cage code of the mask / stencil cages (`SCALE` flag, `use_temp_uniform`). The 8 % wobble of the first
round 2 test was an event simulation artefact: a modifier flag on the mouse events alone does not reach the cage's modal. With the Shift KEY event sent first (as a
real keyboard does) every step of the drag has equal factors (1.119, 1.119 at the end; 1.0, 1.011, 1.027 ... at each move) and the test now demands 1e-3.

### Other changes found by the full run
- `image.bfa_layer_new_from_image` has a property `resample` (default off). Paint Over reference layers (`stack_min.add_reference_layer`) pass `resample=True`: their
  picture must have the size of the painting. (The E change had broken Paint Over into an open painting: `r9_paint_over_ux` failed with "The sizes differ".)
- r4_gui / r8_blend_warning: r8 is a HEADLESS test (it ran windowed in my first report and died in `make_scene`); r4 prints PASS / FAIL lines without the word RESULT,
  so `run_gui.sh` printed nothing for it; r6 printed no summary because the script cut the output at 150 lines (`LINES_MAX`). None of this was a regression.

### Merge-conflict table (upstream files touched in round 2; every other file is BFA only)
| File | Hunks | Size | If a conflict is resolved wrongly |
|---|---|---|---|
| `source/blender/draw/engines/image/image_drawing_mode_layers.cc` | 2 | matrix line (reordered, 4 lines) + pixel aligned test | non-uniform or rotated layers shear / draw wrong; uniform layers unaffected |
| `source/blender/draw/engines/overlay/overlay_cursor.hh` | 1 + include | 6 lines | no 2D cursor in View mode |
| `source/blender/editors/transform/transform_convert.cc` | include + 2 | 8 + 4 lines | Move / Rotate / Scale do nothing in View / Paint mode of a layered image, or move UVs |
| `source/blender/editors/transform/transform_convert.hh` | 1 | 4 lines | link error (extern of the layer conversion) |
| `source/blender/editors/transform/CMakeLists.txt` | 1 | 1 line | link error (new file not built) |
| `source/blender/editors/transform/transform_gizmo_2d.cc` | include + 4 | poll 6, hidden toggle 6, pivot 17, bounds 20 lines | no 2D gizmos for layers; UV gizmos hit while hidden |
| `source/blender/editors/space_image/image_edit.cc` | include + 1 | 5 lines | Alt+RMB cannot place the 2D cursor in View mode |
| `source/blender/makesdna/DNA_space_enums.h` | 1 | 4 lines (new flag bit in an existing flag byte, no struct change) | no "Active Tools" gizmo toggle (the cage and gizmo2d polls then do not compile) |
| `source/blender/makesrna/intern/rna_space.cc` | 1 | 7 lines | `show_gizmo_tool` missing (popover entry errors) |
| `scripts/startup/bl_ui/space_toolsystem_toolbar.py` | 3 | layer tool defs block ~75 lines (BFA block), two list hunks | no layer tools |
| `scripts/startup/bl_ui/space_image.py` | 2 | 1 line (popover entry) + 6 lines (pivot menu for layered images) | no "Active Tools" entry; no pivot menu for layer transforms |
| `scripts/presets/keyconfig/Bforartists.py`, `Bforartists-macOS.py` | 1 each | 9 lines | no W / E / R tool keys and no Alt+RMB cursor for layers |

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
