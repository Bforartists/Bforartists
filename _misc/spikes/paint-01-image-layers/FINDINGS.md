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
