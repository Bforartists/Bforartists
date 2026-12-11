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

## 🔭 Overview (native layers round, latest)

The Layers panel is no longer Python over a mirror. The layer list is a native list like the Grease Pencil one (rows with name, reference / visible / locked toggles, groups with an expand arrow, drag and drop), every layer value is a real property of the image (`image.bfa_layers.layers[i]`), and layers can sit in groups. The undo and wrong-layer problems of the old queue are gone because the queue is gone: one edit is one normal undo step. It is still a research prototype. Open at the end of this section.

### What works, and what does not (this round)
- Works: the list, click to activate, rename, drag and drop to reorder and into groups (one undo step each, tested with real mouse events on the drawn rows), slider drag on Opacity with the real mouse (one undo step), groups in every layer operation, group opacity / visibility in the flat picture and in the editor, Image > New with "Layered", "Convert to Layered Image" and "Flatten to Image" buttons, layered images show a layers icon in image lists and the Outliner, dropping an image file or an .ora file on the editor, Layers button with the active layer name in the header.
- Does not: groups are pass-through only (no isolated group blending); the header button sits at the right end of the header, not in the middle; the "Add as Layer" drop puts the layer on the canvas size, not under the cursor; dropping Asset Browser or Outliner images is not done; Image > Open of an .ora file is not hooked (only the drop is); the `py_roundtrip` Paint Over add-on and its windowed tests still use the old Python mirror and need to be moved to the properties (see below). Keyframes on layer properties are refused.

### Technical
- RNA: `rna_image_bfa_layers.inc`, included at the end of `rna_image.cc` (3 small hunks). A `BfaPaintLayer` pointer has the IDProperty group `L%03d` as data and the image as owner, so reads and writes touch the same keys as the operators. No DNA, no mirror. Property update callbacks tag the image and request the lazy refresh; the undo step is the button's memfile push.
- Groups: FORMAT.md v1.3 (flat list, group stored after its children, `level`, `group`, `expanded`; an older reader sees the leaf layers in order). `Stack::effective_params` combines group opacity, visibility, reference and lock; flatten, GPU drawing and paint target use it.
- Tree: `interface_template_bfa_image_layer_tree.cc`, one drag type `WM_DRAG_BFA_IMAGE_LAYER`. Pressing a row that is not active activates it first (its own undo step, as in the Grease Pencil list), then the drop is one step.
- Tests this round (build `bfa_build_windows_Lite_x64_vc17_Release`): panel_actions_undo 108 / 105 pass (byte / float), groups 52 / 52, tree_ui 17 / 17, ora_drop 4 (byte), flatten_vs_gpu 169 / 169 (two group cases added), and the rest of `proto/run_all.sh` unchanged and passing (out_of_date 25, stroke_refusal 14, refuse_edits 10, render_refresh 7, pixel_tokens 11, save_no_addon 22, merge_down 24, vanilla_roundtrip 20, verify_saved 17, undo walks 0 mismatches). `py_roundtrip` headless: all pass except `b2_handler_cost` (calls the removed `ops.commit_pending`).

## 🔭 Overview

The prototype is one build in which an image in the Image Editor can have layers. You paint on a layer, the editor shows all layers at once, and Ctrl+Z undoes a stroke or a layer operation exactly. No file format changed: a layered image is an ordinary image that carries a small list of its layers, so vanilla Blender opens the file and shows the flattened picture. The same build contains the Paint Over loop (render, paint over it, send the painting back to the camera, the compositor or as planes), one undo step per button. It is a research prototype: single images only (no UDIM), the editor draws the layers on the graphics card, and the stored flattened picture is refreshed a moment after a change, before a save and before a render. Two independent reviews found defects; this round fixed them, replaced tests that could not fail by tests that compare against an independent reference, and added end to end tests that drive the demo with real key and mouse events. What is still open is listed at the end, most important: a stroke that starts within 0.1 s of a slider change is recorded before that change in the undo history.

## 🧑‍🎨 What works, and what does not

**Works**
- Make an image layered, add, duplicate, delete, move, merge down, hide, lock, set opacity and one of ten blend modes, add an image file as a layer, set a layer's position, scale and rotation. Every action is one Ctrl+Z.
- Strokes, fills and gradients go to the active layer. A locked, hidden or reference layer refuses the stroke with a message. While a stroke is running, layer actions and Paint Over buttons are greyed out with "Finish the running stroke or tool first". An edit made in the Layers panel during a stroke is applied right after it.
- A panel edit always reaches the layer it was made on: an opacity drag followed within a moment by Move Down, Delete or New keeps the value on its own layer, and Ctrl+Z straight after a drag undoes the drag and nothing before it.
- Saving keeps everything without any add-on: layers, painting, flattened picture. A file written by a script that bypasses the save (`bpy.data.libraries.write`) is detected on load and the picture is rebuilt from the layers. So is a file in which vanilla Blender painted a layer or the flattened picture and packed it.
- Paint Over Render / Composite / Viewport make the painting in one step (the render stays as a locked reference layer, an empty layer called Paint on top). Refresh Render swaps the reference layer's pixels and keeps the paint, in one step. If the render's Combined pass cannot be read the composited picture is used and a warning says so.
- Send to Camera follows a change of the scene camera (one undo step of its own), and the toggle and Remove find the entry on whichever camera holds it.
- Remove from the camera, compositor and planes gives back what Paint Over changed: the compositor tree it made, "Use Compositing", the Z pass, the plane materials.
- A layer can have a depth number (0 = automatic) that the Layers panel shows when the painting is sent to the camera as planes or by depth; it is saved with the layer.
- F12, Save, Save As, Save Sequence, Pack and autosave all use the up to date picture. A change made by a Python pixel write into a layer or into the flat itself, or a layer image deleted, makes the picture refresh by itself while an Image Editor is open.

**Does not**
- Painting a layered image in the 3D View is refused (the next refresh would erase it). Invert, Flip, Rotate, Resize and Reload in the Image menu are refused on a layered image. Replace is not.
- Painting directly on a layer image in a 3D View is not noticed by its stack.
- Blend modes beyond the ten listed (dodge, burn, soft light, hue, ...) draw and flatten as Mix. UDIM images cannot be layered. A layer must have the same byte/float type as the image.
- `Image.copy()` of a layered image gives a second layered image that shares the same layer images.
- Zoomed in, a moved, scaled or rotated layer shows hard pixels (it is sampled where the flattened picture is sampled); zoomed out it is not averaged (no mip maps).
- A stroke that starts less than 0.1 s after a slider change is recorded in the undo history before the slider change (nothing is lost, but undoing the stroke does not undo the slider change).

## 🔧 Technical details

### Hooks in upstream files (each marked `BFA - paint layers` ... `BFA - end`, each says what breaks when a merge loses it)
`image_instance.hh` (one call, `LayersDrawingMode::try_create`), `image_shader.hh` (two shaders), `shaders/infos/engine_image_infos.hh` (two shader infos), `draw/CMakeLists.txt`, `space_image/CMakeLists.txt`, `space_image.cc` (one `layer_ops_register()` call; the listener asks for a refresh pass on any image change, `image_refresh` runs `refresh_if_stale`), `image_ops.cc` (shared poll of Invert/Flip/Rotate/Resize, Reload poll, refresh in Save, Save As, Save All, Pack, Save Sequence and the autosave flush), `image_undo.cc` (restored tiles noted, flushed), `memfile_undo.cc` and `undo_system_types.cc` (one call each), `render_internal.cc` (refresh in both render operators, on the main thread), `paint_image_2d.cc` (one call `paint_target_for_editor` at stroke start, bucket fill and gradient, region flatten at stroke end, `layer_image_edited` for a layer painted on its own), `paint_image_proj.cc` (refuse projection painting), `rna_image_api.cc` (Image.save, save_render, pack). Everything else is BFA-only: `image_bfa_layers.cc`, `image_bfa_layer_ops.{cc,hh}`, `ED_image_bfa_layers.hh`, `image_drawing_mode_layers.{cc,hh}`, `image_engine_layer*_frag.glsl`. Long BFA comment lines in upstream files are wrapped to 99 columns by hand; `make format` was not run over upstream files.

### The out of date rule
The flat picture is only an output. A whole-image `flatten` records, per flat: a runtime signature (layer image session ids, visibility, reference, opacity, blend, transform), a pixel token per layer image, and the full update id of the flat's own buffer, and tags that buffer with a flag. `is_out_of_date` compares all of it.
- The pixel token is the layer ImBuf's full update id (every whole-buffer write replaces it: Python `pixels` writes, undo snapshots, resize) and its dirty flag. The dirty flag is what notices a Python write into a layer: the token recorded at the last flatten says "clean", the write leaves the buffer "dirty". A layer that was not loaded when the flat was refreshed (a file just loaded) adopts its first loaded state unless it is already edited.
- A write into the flat itself replaces the flat's full update id. A regenerated flat buffer (colour space change, reload, undo) lacks the flag. `Image.update()` on a flat also replaces the id, so it marks the picture out of date: code that only wants the GPU copy dropped calls `gl_free()`.
- Parameter changes, memfile undo and Python pixel writes only mark the flat out of date. It is refreshed before save, autosave, render, image save and pack, shortly after the last change by a modal timer (`image.bfa_layers_lazy_refresh`), and at once in background mode. Who requests the timer: the layer operators, the paint tools, undo, and `refresh_if_stale`, which the Image Editor runs when an image changed (its listener tags a refresh on any NC_IMAGE notifier except painting, and on NC_ID removal) and skips for a flat whose last refresh failed (reported once per state of the stack). No editor open: no notifier, the picture is refreshed at save, render and pack.
- A stroke blends only its rectangle at its end and never records anything.
- The stored `signature` string (layer image names, parameters, and a checksum of the packed bytes of the flat and of every layer image) is written by `pack_stack` only: from the save callback and the Layers panel's pack operator. `IMAGE_OT_pack` and `Image.pack()` store none (such a flat is re-blended on load, which is always correct). On load a flat is trusted only if it is packed and the signature matches the stack and the packed bytes as loaded; pixels changed by vanilla Blender (a layer or the flat painted and packed) change the checksum, so such a flat is re-blended.
- The group `bfa_paint` is read by `stack_read` and written natively by `stack_write` (unknown keys are kept, `version` is written back as read, `signature` is dropped by every rewrite). Python writes it in two places that bypass the native writer: the Layers add-on writes opacity and depth while a slider is dragged (undone or committed by `image.bfa_layer_set` right after), and its OpenRaster import writes a whole new group (no signature, unknown keys not kept). Runtime maps are keyed by session uid and cleared before a file load.
- Cost of a whole refresh, measured: 3 ms (1920x1080 byte, 6 layers), 26 ms (4K byte), 53 ms (4K float). The first stroke after a file load marks the flat out of date once (the buffer turns dirty); the first stroke after a save does not (measured by `g4_files`: stale after load True, after save False).

### Layers panel edits
The panel is a mirror (a CollectionProperty rebuilt by a timer) because a UIList cannot draw custom property groups. Every row carries the datablock name of its layer image and an edit is addressed by that name; the stack index is looked up when the edit is applied. Opacity and depth are written live into the stack while dragging and sent to `image.bfa_layer_set` as one undo step 0.1 s after the last change. The edit waits in a queue only while the native operator refuses (its poll is false exactly while a stroke or tool owns the undo step; no other modal operator matters). Every layer button is a wrapper operator that first commits the queue; Ctrl+Z commits it first, or, when a stroke owns the step, drops it, reverts the live write and rebuilds the panel. Grouping the slider's undo steps natively (`OPTYPE_UNDO_GROUPED`) was not done: the layer operators push their own steps (a layer-op step plus the memfile step), outside the operator undo path that flag acts on.

### Undo design
A layer operation is one user step made of two stack entries: a skipped `BFA_LAYER_OP` step holding sparse tile snapshots of the layer images the operation created, deleted or rewrote, and the memfile step it requests (datablocks and the `bfa_paint` group). Decoding the first only queues pixels, applied after the memfile decode (the memfile read re-creates image datablocks with blank buffers). Operators refuse while an undo step is being built (`step_init`). Buttons stay at one step through combined operators: `bfa_make_layered(as_reference, paint_layer)` and `bfa_layer_replace_pixels(source, delete_source)`. Layer images are only created and deleted inside an operator's own step, so an undo never removes an image that something references from another state. The one way to a dangling pointer is a script that links a flat to a camera background, material or node without an undo step and then undoes past the flat's creation (the add-on operators that link all carry OPTYPE_UNDO). The same rule bites Python code that changes data from a handler or a timer: a datablock changed without an undo step is not read again by an undo of an earlier step. The camera follow therefore pushes its own step, and is not run after an undo or redo.

### Paint Over handler cost
The depsgraph handler no longer loops over all objects: the painting's plane object names are stored on it, and the handler works from a registry of the paintings shown as planes or depth composite (a name lookup of an object is a linear search here: 0.4 ms for 10000 objects). Measured in `b2_handler_cost`: 0.011 ms (100 objects), 0.074 ms (10000 objects, 1 painting), 0.127 ms (10000 objects, 10 paintings) per update, budget 0.2 ms; before: 5 to 26 ms. The handler cannot skip work by looking at `depsgraph.updates`: a painting that nothing in the scene uses is not in the dependency graph.

### Tests (this build; run with `BLENDER_USER_RESOURCES` under `tmp_join`, never the folder of `try_it.bat`)
Runners: `proto/run_all.sh` (byte and float), `py_roundtrip/run_all.sh <names>` (headless), `py_roundtrip/run_gui.sh <names>` (windowed), `py_roundtrip/run_repro.sh <names>` (windowed, on the demo of `try_it.py`, real `event_simulate` strokes and real Ctrl+Z / Ctrl+Shift+Z key events).

| Test | What it checks | Result byte / float |
|---|---|---|
| `proto/test_panel_actions_undo` | every panel action and undo / redo, depth row, unknown keys kept | 89 / 86 pass |
| `proto/test_out_of_date` | the out of date rule | 25 / 25 |
| `proto/test_flatten_vs_gpu` | stored flat against the GPU drawing, 11 cases x 6 views (zoom 1 with pans 0 / half pixel in x, y and both, zoom 2 with pans 0 and (0.5, 0.5)), interior within 1/255 | 143 / 143 |
| `proto/test_pixel_tokens` | Python write into a layer, into the flat, a deleted layer image: stale at once, current by itself within 3 s, equal to the numpy blend | 11 / 11 |
| `proto/test_vanilla_roundtrip` | a file that went through vanilla Blender (flat painted, layer painted, either packed, a parameter changed): the loaded flat equals the numpy blend of the loaded layers. Skips with a SKIP line when the vanilla exe is missing | 20 / 20 |
| `proto/test_save_no_addon` | background save without add-on, stale flat on load; the sub-process steps are checked (exit code, SUMMARY, no FAIL) | 22 / 22 |
| `proto/test_stroke_refusal`, `test_refuse_edits`, `test_render_refresh`, `test_merge_down`, `verify_saved` | layer operator during a real stroke, projection and Image menu refusal, F12 through the invoke path, merge down vs flatten, saved file (the layers and the flat must be packed) | 15 / 15, 10 / 10, 7 / 7, 24 / 24, 17 / 17 |
| `proto/test_undo_walk_mixed` (walk, history, save) | undo / redo / random walks mixing strokes and layer operations | 0 mismatches in 6 runs |
| `py_roundtrip` headless | r1 79, r2 5, r3 18, r5 19, r8 6, t1 12, t4 30, t5 5, t5b 8, t6 67, t7 6, `b2_handler_cost` 8 | all pass |
| `py_roundtrip` windowed | r4 5, r6 138 (every button 1 undo, 1 redo, exact restore, plus the stored flat checked without a refresh call), r7 5 | all pass |
| end to end on the demo | `g1_layer_chaos` 67, `g2_pending_edits` 15, `g3_paint_over_walk` 38, `g4_files` 17, `g5_debounce_order` 11, `g6_fast_sequences` 7 | all pass (byte only: the demo is a byte image) |
| `py_layers` old plain-Blender tests | datamodel, undo bisect, undo measure | run clean |

What is compared, honestly:
- Every state is read twice. First WITHOUT any refresh call: the test waits for the native lazy refresh (polls `image.bfa_layers_refresh(check_only=True)` for at most 3 s, a still stale flat is a failure) and compares the stored flat with an independent numpy blend of the layer pixels (tolerance 1.5/255 byte, 2e-4 float). Then after an explicit refresh, compared with the state recorded when it was made. `pcommon.state_lazy`, `test_undo_walk_mixed`, `gui_common.lazy_flat_errors` and the `g*` tests do the first; `test_out_of_date`, `test_panel_actions_undo` and `snapshot()` keep the refreshed comparison.
- The numpy reference places layers by whole pixel offsets (any layer size); stacks with a scaled, rotated or fractionally moved layer have no numpy reference and are checked only against the GPU drawing.
- The tests that parse their own sub-processes fail when a sub-process crashes or prints no check. The always true checks of the previous round (`r1` depths compared with themselves, `t7_persist` active layer, `r7` compositor "ran", `verify_saved` accepting an unpacked generated image) now compare against the painting's depths, the saved active layer, captured pictures, and require a packed flat and layers. `r6` renders again before it reads the Combined pass and fails when `render_pixels.last_source` is not `COMBINED` (a silent fallback to the composited picture is also reported to the user now).



### Open defects
- A stroke that starts less than 0.1 s after a slider change is recorded before that change in the undo history (`g5_debounce_order` A shows the order "Set Paint Layer, Image Paint, Set Paint Layer").
- `bpy.data.libraries.write` has no save hook (repaired on load); `Image.copy()` shares layer images; 3D texture painting on a layer image itself and `IMAGE_OT_replace` on a layered image are not covered.
- A script that only writes a stack parameter as a custom property (no notifier exists for it) leaves the flat out of date until something asks for a refresh (`test_pixel_tokens` step 4).
- The refresh request for a layer image deleted in the Outliner goes through the NC_ID removal notifier; a script's `batch_remove` sends none, so that path is read in the code and not exercised by a test (the test sends an unrelated image notifier instead).
- The numpy reference of the tests places layers by whole pixel offsets only; stacks with scaled, rotated or fractionally moved layers are checked only against the GPU drawing (`test_flatten_vs_gpu`, 1/255 interior, six views each), not against numpy.
- The accumulator is two screen-sized RGBA16F textures per draw (pooled); no mip maps.
- The undo history of the demo (`try_it.py`) starts at one step "Demo scene"; undoing past it goes back to the empty startup file (Blender cannot clear its undo history from a script).
- Not verified: the depth row was driven through the add-on's item (`bfa_pl_items[...].depth`), not by clicking the drawn field; the projection refusal was checked on one plane in one view; layout only at one display scale; the C++ was built and run on one machine (Windows, Vulkan, RTX 4090).
