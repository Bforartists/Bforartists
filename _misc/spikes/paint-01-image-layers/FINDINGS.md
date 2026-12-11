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

Krita and GIMP opening our `.ora`. Painting on a model through a layered texture. UDIM. Layers
with offsets or other sizes. Cycles. Anything on a build with PR 167202.

### Pictures

- `py_layers/pictures/layers_panel_view_mode.png`, `layers_panel_paint_mode.png`,
  `grease_pencil_layers_panel.png`
- `py_roundtrip/pictures/composite_over_render.png` (made before the effect method existed),
  `camera_planes_side_view.png`

---

# 🎨 Spike 2: GPU stack drawing, layer undo, one datablock

10 December 2026. GPU drawing is on this branch. Layer undo is on
`paint-2027-spike-layer-undo` (worktree `D:\bfa_wt\paint-spike2\src`), branched from spike 1.
Each track was built by one agent and reviewed by another.

## 🔭 Overview

The two design changes from spike 1 were tested, and both work in the main case. The editor can
draw the layer stack on the graphics card, so reference layers are visible while painting and
opacity responds in about a millisecond. Layer operations can be undone and redone exactly when
mixed with brush strokes. Both prototypes also showed where the simple version breaks: the picture
on screen and the picture stored in the file can drift apart, graphics memory becomes the limit,
and the undo design is fragile outside paint mode. A third study answered the "one image" question:
look like one image now, become one image when Blender ships its multi-layer container.

Direction set by the maintainer after this spike: focus on OpenRaster files, interface, usability,
caching, layer tools and transform tools. Adapt to Blender's multi-layer images when they ship.

## 🧑‍🎨 What we learned

### 🖥️ Drawing the stack on the graphics card

| | Spike 1 | Spike 2 |
|---|---|---|
| 👁️ Reference layer while painting | Invisible | Visible |
| 🎚️ Opacity change, 4K, 30 layers | 130 to 240 ms | 1 to 2 ms |
| 🧹 500 px brush, 30 float layers | 673 ms per stroke | 361 ms (plain picture: 321 ms) |
| ✋ Drag a 4K layer | Not possible | About 1.3 ms per frame |

- ✅ All ten blend modes match an independent reference to about 1 in 255, on Vulkan and OpenGL.
- ❗ **Screen and file can disagree.** The stored picture is only refreshed where a stroke landed.
  After an opacity change it becomes a patchwork. A moved, rotated or differently sized layer
  shows in the editor and never reaches the stored picture.
- 🧠 **Graphics memory is the new limit.** 30 float layers at 4K take 5.0 GB. First show of those
  layers takes about 2 seconds.

### ↩️ Layer operations with undo

- ✅ New, duplicate, merge, delete, move and opacity, mixed with real brush strokes and Ctrl+Z:
  exact through a full walk back, forward and 50 random moves.
- ✅ One action is one Ctrl+Z. Deleted layers leave nothing in the file.
- ❗ Three ways to lose pixels remain: a layer operation while in sculpt mode, a layer picture
  renamed by script between operations, and leftover undo data applied to another file after load.
- 💾 Undo memory: a merge of two 4K float layers stores 768 MB. One step larger than the undo
  memory limit erases the whole history.
- 🐢 Every ordinary undo in the file now re-blends every layered painting: 157 ms with 30 layers
  at 4K, against 6 ms.

### 🧩 One image or many

- 🪄 Now: name layer pictures with a leading dot (`.Matte_01.Trees`). Every image picker then
  shows one picture, in Bforartists and in plain Blender. Tested.
- 🔮 Later: Blender's `texture-stack` branch keeps several paintable pictures in one image. It has
  no order, opacity, blend mode or flattened result, and is float only. Our settings go on top.
- 🚫 Ruled out by test: multilayer EXR as storage (painting and saving destroyed the other
  layers), UDIM tiles as layers, our own data structure.
- Full table: `one_datablock/OPTIONS.md`.

### 🧭 What the real design needs

1. A stored picture with an "out of date" state, set by any change, refreshed lazily and always
   before save and render. The flatten must handle transforms, other sizes and mixed layer types.
2. A graphics memory budget: a below/above cache so a stroke frame draws 3 textures, no unused
   mipmaps, 8-bit layers kept 8-bit, eviction across paintings.
3. Layer undo as real image undo steps, identified by session id and not by name, storing only
   what changed, with defined behaviour in every mode.

## 🔧 Technical details

### GPU drawing (`gpu/`, this branch)

- New `draw/engines/image/image_drawing_mode_layers.{cc,hh}` and two shaders. Mix uses premultiplied
  blend state, other modes a ping-pong shader pass. Byte sRGB stacks are accumulated sRGB-encoded,
  float stacks scene-linear. Upstream files: 10 files, +159 / -17 on top of spike 1.
- Strokes flatten once at stroke end. `BFA_LAYERS_FLATTEN_PER_DAB=1` and `BFA_LAYERS_FLATTEN_MS`
  restore or throttle. `BFA_LAYERS_GPU=0` shows the flat.
- Layer keys `offset_x`, `offset_y`, `scale`, `rotation` are drawn on the GPU only (FORMAT v1.1).
- VRAM per layer with mipmaps: 85 MiB (4K byte), 171 MiB (4K float), 683 MiB (8K float).
  Measured per process: 4K float 5 / 10 / 30 layers = 879 / 1732 / 5146 MiB.
- First draw, 4K: byte 323 / 443 / 608 ms, float 489 / 580 / 1900 ms for 5 / 10 / 30 layers.
- Open defects: float layer in a byte stack and byte layers in Display P3 or Rec.1886 draw with
  wrong brightness. Byte Add is not clamped on screen but is in the flat. The texture size limit
  preference downscales layers. A failed texture allocation would draw as a solid error sheet
  (from reading). Repeat mode falls back to the flat. Stroke-end flatten ignores a failed flatten.
- The "blurry at 1:1 with a linear sampler" effect is the editor's half-pixel centring.
- Not checked: 8K, VRAM exhaustion, GPUs other than an RTX 4090, tablets, UV editor with UVs.

### Layer undo (`undo/` on `paint-2027-spike-layer-undo`)

- New `space_image/image_bfa_layer_ops.{cc,hh}`: eight operators and undo type `BFA_LAYER_OP`.
  Each operator pushes a pixel snapshot step with `use_memfile_step`, so a memfile step follows
  and the user sees one step. Decoding queues snapshots by image name; a hook at the end of every
  memfile decode applies them, clears `ID_RECALC_SOURCE` on stack images and re-flattens.
- Root cause of "layers go black": an Image re-created by memfile undo keeps `recalc` set to all
  flags, and the next memfile read then drops its pixel cache.
- Upstream files: 4 files, +15 / -1.
- 4K timings, byte / float: new 15 / 64 ms, duplicate 39 / 95 ms, merge 47 / 124 ms.
  Step data: duplicate 64 / 256 MB, merge 192 / 768 MB.
- Open defects: queue not drained when the previous step is a sculpt step, and never cleared on
  file load. Snapshots keyed by name. Full-layer copies. Unconditional re-flatten on every memfile
  decode. Merge consumes a locked top layer. Deleting a layer picture from the Outliner and
  undoing returns it blank.
- Merge risk: `brecht/img-undo-changeset` ties image undo to a changeset id that these snapshots
  do not carry. `brecht/tex-paint-perf` rewrites `image_undo.cc`, where spike 1 has two hooks.

### Upstream branches read (refs `brecht/*` in the main checkout, nothing merged)

`texture-stack` (37 commits, 178 files, +21.6k lines, 1 commit on main so far): `ImageLayer` and
`ImagePass` in DNA, generated passes float only, undo keyed by tile, layer and pass name, all
layering in shader nodes. `img-refactor-gpu` and `img-refactor-partial-update` are mostly on main.

---

# 🎨 Prototype (merged)

## 🔭 Overview

The prototype is one build in which an image in the Image Editor can have layers. You paint on a layer, the editor shows all layers at once, and Ctrl+Z undoes a stroke or a layer operation exactly. No file format of Blender changed: a layered image is an ordinary image that carries a small list of its layers, so vanilla Blender opens the file and shows the flattened picture. The layer list is a native tree like the Grease Pencil one (rows with name, reference / visible / locked, groups, drag and drop), every layer value is a real property of the image (`image.bfa_layers.layers[i]`), and pictures from files or from a render can be added as layers whatever their colour depth. The same build contains the Paint Over loop (render, paint over it, send the painting back to the camera, the compositor or as planes). It is a research prototype: single images only (no UDIM), the editor draws the layers on the graphics card, and the stored flattened picture is refreshed a moment after a change, before a save and before a render.

## 🧑‍🎨 What works, and what does not

**Works**
- Make an image layered (Image > New with "Layered", or "Convert to Layered Image"), add, duplicate, delete, move, merge down, hide, lock, group layers, set opacity and one of ten blend modes, set a layer's position, scale and rotation. Every action is one Ctrl+Z.
- Add Image as Layer, dropping an image file, dropping an .ora file ("Add as Layer" first, "Open Image" second): 8-bit pictures go into a float painting with an Info message, float or 16-bit pictures into an 8-bit painting with a Warning that says what is lost (the drop menu says "Add as 8-bit Layer" then). Sequences, UDIM, movies and render results are not offered and say what to do instead. Everything is checked before anything changes; a drop of several files is one Ctrl+Z.
- OpenRaster export and import keep groups, the selected layer, hidden reference layers and reference groups. An isolated group of another program with opacity below 1 imports as a pass-through group and the import says so.
- Strokes, fills and gradients go to the active layer. A locked, hidden or reference layer refuses the stroke with a message.
- Saving keeps everything without any add-on, byte and float. A float painting looks the same after a reload.
- Python and the UI can hold a reference to a layer (`img.bfa_layers.layers[2]`): it stays valid while the layer exists and follows it through reorders. After the layer is deleted, Flatten to Image, undo or a file load the reference reads defaults and ignores writes; it does not crash.
- Paint Over Render / Composite / Viewport make the painting (or add the picture into the open one, byte or float) in one undo step. Their options "New Painting" and "Into Current Painting" are in the Paint Over menu and the dropdown arrow of the tool shelf; Shift+click still starts a new painting. Whether a render already shows the painting is judged from what the render held when it was made.

**Does not**
- Painting a layered image in the 3D View is refused. Invert, Flip, Rotate, Resize and Reload in the Image menu are refused on a layered image. Painting directly on a layer image in 3D is not noticed.
- Groups are pass-through only (no isolated blending); Merge Down inside a group below full opacity is refused (merged layers cannot reproduce a pass-through group's picture). Blend modes beyond the ten listed draw and flatten as Mix. UDIM cannot be layered. Keyframes and drivers on layer properties are refused.
- Delete / X over a row does nothing (no key bound), the Delete entry of the context menu works. The header Layers button sits at the right end of the header.
- A later option: "Convert Painting to Float", so a 8-bit painting does not lose anything when a float picture is added.

## 🔧 Technical details

### Data model
`FORMAT.md`: `bfa_paint` on the image, one `L%03d` group per entry, version 1 (no groups) or 2 (groups). The writer (`stack_write`) updates the groups in place, so IDProperty pointers of surviving layers stay valid. The reader repairs a broken nesting locally. Pixel convention: float premultiplied scene linear, byte straight in the image's byte colour space; a float flat has alpha mode Premultiplied (a Straight float flat is packed as EXR and multiplied twice on reload; files saved that way are not trusted on load and are rebuilt from the layers).

### Hooks in upstream files (each marked `BFA - paint layers` ... `BFA - end`, each says what breaks when a merge loses it)
`draw/engines/image/image_instance.hh` (one call), `image_shader.hh`, `shaders/infos/engine_image_infos.hh`, `draw/CMakeLists.txt`, `space_image/CMakeLists.txt`, `interface/CMakeLists.txt`, `UI_interface_c.hh` (one declaration), `rna_ui_api.cc` (the template function), `interface_icons.cc` (layers icon for a layered image), `space_outliner/outliner_draw.cc` (same icon), `space_image.cc` (`layer_ops_register()`, the refresh listener), `image_ops.cc` (shared poll of Invert/Flip/Rotate/Resize, Reload poll, refresh in Save, Save As, Save All, Save Sequence, Pack and the autosave flush; three one-call hooks for the "Layered" checkbox of Image > New), `image_undo.cc`, `memfile_undo.cc`, `undo_system_types.cc`, `render_internal.cc`, `paint_image_2d.cc` (stroke target, bucket fill, gradient, region flatten), `paint_image_proj.cc` (refuse projection painting), `rna_image.cc` (declaration, call, include of the `.inc`), `rna_image_api.cc` (Image.save, save_render, pack), `WM_types.hh` (one enum value `WM_DRAG_BFA_IMAGE_LAYER`), `scripts/startup/bl_operators/image.py` (file drop menu and "Add as Layer"). BFA-only: `image_bfa_layers.cc`, `image_bfa_layer_ops.{cc,hh}`, `ED_image_bfa_layers.hh` (also the drag data struct), `interface_template_bfa_image_layer_tree.cc`, `rna_image_bfa_layers.inc`, `image_drawing_mode_layers.{cc,hh}`, `image_engine_layer*_frag.glsl`.

### The out of date rule
The stored picture is only an output. A whole-image `flatten` records a runtime signature of the stack, a pixel token per layer image and the update id of the flat's own buffer. `is_out_of_date` compares all of it. Parameter changes, memfile undo and Python pixel writes only mark it; it is refreshed before save, autosave, render, image save and pack, a moment after the last change by a timer, and at once in background mode. The stored `signature` string (names, parameters, checksum of the packed bytes) is written by `pack_stack` only; on load a flat is trusted only if packed, matching, and (float) Premultiplied. Cost of a whole refresh: 3 ms (1920x1080 byte, 6 layers), 26 ms (4K byte), 53 ms (4K float).

### Undo design
A layer operation is one user step: a skipped `BFA_LAYER_OP` step with sparse pixel snapshots of the layer images it created, deleted or rewrote, and the memfile step it requests. The layer operators carry neither OPTYPE_UNDO nor OPTYPE_REGISTER (Adjust Last Operation could undo another operator's step, Blender #101743). Steps that must be one (a drop of several files, an OpenRaster import) are grouped by two internal operators, `image.bfa_undo_group_begin` / `_end`; the operators in between hand their recording to the group and `_end` pushes one step. A tree drag makes the dragged node active inside its own step. Property edits in the UI are the memfile step of the button.

### Tests (final build; `BLENDER_USER_RESOURCES` under `tmp_join`)
| Test | Result byte / float |
|---|---|
| `proto/test_panel_actions_undo` (every panel action, undo / redo; file add included for float) | 108 / 108 |
| `proto/test_groups` | 53 / 53 |
| `proto/test_tree_ui` (real mouse events on the drawn rows) | 17 / 17 |
| `proto/test_ora_drop` | 4 / 4 |
| `proto/test_review3` (held references, version rule, repair, merge in groups, byte/float conversion, UDIM refusal, ORA export/import, one undo step, float save and reload, two editors) | 33 / 33 |
| `proto/test_out_of_date`, `test_flatten_vs_gpu` | 25 / 25, 169 / 169 |
| `proto/test_stroke_refusal`, `test_refuse_edits`, `test_render_refresh`, `test_pixel_tokens` | 14, 10, 7, 11 (both) |
| `proto/test_save_no_addon`, `test_merge_down`, `test_vanilla_roundtrip`, `verify_saved` | 22, 24, 20, 17 (both) |
| `proto/test_undo_walk_mixed` (walk, history, save) | 0 mismatches in 6 runs |
| `py_roundtrip` headless | r1 79, r2 5, r3 18, r5 17, r8 6, t1 12, t4 30, t5 5, t5b 8, t6 67, t7 6, t8 2, t9 24, t11 11 |
| `py_roundtrip` windowed | r4 5, r6 138, r7 5, r9 204, r10 27 |
| end to end on the demo (`run_repro.sh`) | g1 55, g2 13, g3 37, g4 17, g5 8, g6 7 |

The `proto` byte/float suite ran on the build before the last small changes (an explicit layer name is used as given, formatting); `test_groups`, `test_ora_drop`, `test_review3` (byte) and everything in `py_roundtrip` ran on the final build. The reviewer's repros `rna_life.py` (new, set, delete, bake), `rna_misc.py`, `float_save.py`, `plain.py`, `merge_group.py` run without a crash and with the expected result.

### Expected merge conflicts
| File | Why | Resolution |
|---|---|---|
| `WM_types.hh` | `brecht/texture-stack` adds drag types near `WM_DRAG_SHAPE_KEY` | keep both values; only the enum value is ours |
| `UI_interface_c.hh` | the same branch adds template declarations next to ours | keep both lines |
| `image_ops.cc` (`image_new_draw`, `IMAGE_OT_new`, `image_new_exec`) | the same branch adds `multilayer` beside `tiled` | keep their property, re-add our one-line calls after it |
| `paint_image_2d.cc` | `blender/pr-167202` changes the same three `ED_space_image` lines | take their form, re-apply our target call on it |

### Open defects
- A stroke that starts less than 0.1 s after a slider change may be recorded before that change (only the older add-on slider path; the native properties are the button's own step).
- Not done from the third review: property undo tests driven by real widget clicks (they still write through Python and push the step), a real drag of a non-active row in `test_tree_ui` (the behaviour was changed, see Undo design), the non-refreshing comparison in the group and tree tests, an old-format float file written by an earlier build (the distrust path is read in code, not exercised), the F2 rename cancelled with Esc leak (24 bytes, not compared with the Grease Pencil tree), a real-click test of the Paint Over dropdown arrow.
- `bpy.data.libraries.write` has no save hook; `Image.copy()` shares layer images; 3D painting on a layer image itself is not covered.
- Not verified: layout at one display scale, one machine (Windows, Vulkan).
