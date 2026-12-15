# Image Editor Painting 2027: Pieces, Layers, Render Round Trip, Camera Planes

Draft 5, 2026-12-10. Status: proposal, decisions in section 7 recorded. Sizes are estimates made
without measuring the work. Draft 3 reorders the tiers around the goal in section 0. Draft 5 adds
section 4.1, the layer and pixel tools modelled on tools Bforartists already has, 4.2, the notes
from the first hands-on, and 4.3, other layered file formats.

This is the design note for making the Image Editor's paint mode a place where real 2D work can be
finished: texture editing, matte painting over a render, and concept bashing from the 3D viewport.
Brush engines are a separate subject, and the one we have is good enough to start. This note
covers what the brushes need around them to be useful.

## 0. The goal

From the maintainer, 27 November 2026. Layers matter, but they are a means. The goal is:

1. **Work with pieces of images together.** Drop pictures in, move, scale, rotate and distort
   them with gizmos, cut bits out, blend them. Photo bashing.
2. **Pull from the render, push back into the render.** One click each way.
3. **Draw the way Grease Pencil draws**, but straight onto an image. Same tools, same places.
4. **Familiar, fast, easy.** Nothing to set up, nothing to look up.
5. Together these make **texture painting in the Image Editor really useful**.

## At a glance

> 🎨 **One story: drop it in, move it, paint it, send it back to the render. Never leave.**

| Tier | Name | The artist can now... | Size |
|---|---|---|---|
| 0 🧱 | Foundations | (nothing yet: layer data, flatten, gizmo speed and undo proven in a prototype) | M |
| 1 ✋ | Pieces | drop or paste pictures in as layers, move, scale, rotate and distort them with a gizmo, cut bits out, erase, paint on layers | L |
| 2 🔁 | Render Round Trip | paint over a render or the viewport with one button, and have the paint come out on top of every new render and show in the camera | M |
| 3 ✏️ | Draws Like Grease Pencil | find the Grease Pencil tools in the same places: shapes, eyedropper, erase, same keys | M |
| 4 🎥 | Camera Planes | split the layers into planes in front of the camera, with depth | S to M |
| 5 💾 | Layer Files and Depth | exchange layered files with Krita, group and mask layers, crop | M |
| 6 🏔️ | Selections, Projection, Adjustments | use full selections with every brush, project the painting onto geometry, adjustment layers | L |

Tiers 1 to 3 are the goal itself and come first. Tier 4 is small and can be built alongside. All
six are wanted in 2027. Tiers 5 and 6 are the ones that slip into 2028 if something has to.

**Is it possible?** Yes. Nothing here needs a new kind of technology. The honest picture:

- The pieces mostly exist: 25 blend modes, a 3x3 image transform, a tile undo system, a 2D gizmo, a
  camera-frame plane importer, a "new image from pixels" function.
- What is missing is the idea of a layer. Today every stroke writes straight into the one buffer of
  the image shown in the editor. There is no stack, no selection, and nothing that moves pixels.
- The hard parts are speed while painting on large images with many layers, and undo of stack
  changes. Both are known problems with known answers (section 5).

## 1. What exists today

Checked in the source on 27 November 2026.

| Area | Today | Where |
|---|---|---|
| Stroke target | The image shown in the editor, its own buffer, byte or float. One line decides it | `sculpt_paint/mesh/paint_image_2d.cc:1665` |
| Undo | 64 px tiles, keyed by image. Works for any image without extra code | `space_image/image_undo.cc`, `paint_image.cc:121` |
| Layers | None. Texture Paint "slots" are a list of separate images to choose from, not a stack | `DNA_material_types.h:260` |
| Blend modes | 25 modes in the image library, threaded | `IMB_imbuf.hh:210`, `imbuf/intern/rectop.cc` |
| Moving pixels | Only flip and rotate by 90 degrees for the whole image. No crop operator | `image_ops.cc:3006`, `3074` |
| Selection | None in paint mode | `space_image.py:1359` |
| 2D gizmo | Shared by the UV editor and the Sequencer. Switched off in paint mode | `transform_gizmo_2d.cc:82`, `229` |
| Drop a file | Opens the picture and replaces what the editor shows | `bl_operators/image.py:304` |
| Paste | Makes a new image called "Clipboard" | `image_ops.cc:3228` |
| Render Result | Cannot be painted. Bforartists hides paint mode for it. No "copy render to image" operator | `space_image.py:1251` |
| Viewport snapshot | `Image from View` already makes an image from the 3D view and can project it back | `paint_image_proj.cc:6571` |
| Camera display | Camera background images with opacity, front or back, fit or crop | `DNA_camera_types.h:164` |
| Planes | `Import Images as Planes` can size a plane to the camera frame and track the camera. It does not parent to it | `bl_operators/image_as_planes.py:620` |

Bforartists has no changes in the paint stroke code today, so there is nothing of ours to break
there, and nothing to carry through merges yet.

## 2. Principles

1. **Files stay compatible.** A layered painting opens in vanilla Blender. There it shows as the
   flat picture, and every layer is present as a normal image. Nothing is lost on a save there.
2. **A layer is an Image.** No new kind of data. Anything that works on an image (save, pack, use
   in a material, use in the compositor, paint in the 3D view) works on a layer.
3. **One click per intent.** "Paint over this render", "show it in the camera", "make planes" are
   single buttons, not recipes.
4. **Drag and drop first.** Pictures arrive by dropping or pasting, and land under the cursor with
   the gizmo already on them.
5. **Native where speed or the editor is involved.** The layer stack, flatten, stroke target and
   gizmo are C++. Setup operators such as the camera planes can be Python.
6. **Opt-in until it has passed a beta**, same six steps per tier as the animation campaign
   (`anim-rig-06-campaign-2027.md`, section 2).

## 3. The data model

### 3.1 Recommended: a stack of Images, described on the flat image

```
Image "Matte_01"            <- the flat result. This is what materials, the compositor
  |                            and vanilla Blender see.
  +- layer stack (custom properties on the image)
       3  "Highlights"   Image "Matte_01.Highlights"   Add      60 %
       2  "Trees"        Image "Matte_01.Trees"        Mix     100 %   moved, scaled
       1  "Paint"        Image "Matte_01.Paint"        Mix     100 %   <- active
       0  "Render"       Image "Matte_01.Render"       Mix     100 %   locked
```

- The stack lives in **custom properties** on the flat image: for each layer a pointer to its
  Image, name, visible, locked, opacity, blend mode, a 2D transform (offset, rotation, scale, and
  four corners for perspective), and a **reference** switch.
- A **reference layer** is seen in the editor but left out of the flat result. The render under a
  paint-over is one. So the flat image holds the paint alone, with transparency, and can be laid
  over a new render or over the live viewport (Tier 2). Traced photos and guides use it too.
- Custom properties are kept by vanilla Blender on load and save, and the pointers keep the layer
  images alive. A Bforartists-only DNA struct would be dropped by vanilla on save, so it is not
  used. This follows the rule in `CLAUDE.md`.
- A stroke goes to the active layer's image. That is the one-line redirect in
  `paint_2d_new_stroke`. Fill and gradient read the editor image directly in two more places.
- Undo of strokes comes for free, because the tile undo is keyed by image.
- Layers may be smaller or larger than the canvas. A dropped photo keeps its own resolution until
  the artist applies the transform.

### 3.2 Alternatives considered

| Option | For | Against |
|---|---|---|
| **Stack of Images in custom properties** (recommended) | Vanilla compatible, undo for free, small change to the stroke code | Many image datablocks, needs naming and cleanup rules |
| New DNA struct for layers | Clean, fast to read | Lost when vanilla saves the file. Breaks the compatibility promise |
| One multilayer EXR per painting | One file on disk, Krita reads it | Packed multilayer cannot be painted today, undo does not cover passes, float only |
| A compositor node group as the stack | Non-destructive, vanilla renders it | Slow to paint through, heavy UI, wrong tool for bashing photos |
| Wait for Blender's layered textures | No merge burden | Designed in 2022, still not shipped, aimed at PBR materials and not at 2D painting |

### 3.3 On disk

- Inside the blend: layers are packed images, like any painted image today.
- Flat export: `Save As` on the flat image, unchanged.
- Layered export and import: **OpenRaster (.ora)** first, see 3.4. Multilayer EXR second, for
  float work. PSD import later, and only if the image library we ship can read PSD layers. That
  has to be checked, it is not verified.

### 3.4 What OpenRaster is

OpenRaster is an open file format for layered pictures, made by the open source graphics programs
so they can pass layered work to each other. It plays the role PSD plays between commercial
programs, but the specification is public and short. The file ending is `.ora`.

An `.ora` file is a zip archive. Rename it to `.zip` and it opens:

```
painting.ora
  mimetype              the text "image/openraster"
  stack.xml             the layer list: order, names, and per layer the settings below
  data/layer0.png       one PNG per layer
  data/layer1.png
  mergedimage.png       the flat picture, for programs that only want the result
  Thumbnails/thumbnail.png
```

| | |
|---|---|
| Per layer it stores | name, visible, opacity, blend mode, position (x, y), and groups of layers |
| Reads and writes it | Krita, GIMP, MyPaint |
| Does not read it | Photoshop |
| Why it suits us | A zip, PNGs and a small XML file. We can write and read it with what Bforartists already ships, no new library |

Limits to know about:

- **No float.** Layers are PNG, so 8 or 16 bit. A paint-over of a scene-linear render loses its
  range above white. That is what the multilayer EXR export is for.
- **Position only.** A layer has x and y, no rotation or scale. On export, layers with a pending
  transform are written already transformed. The layers in the blend file are not touched.
- **No masks or adjustment layers** in the standard. Programs add their own extras, which others
  ignore. When Tiers 5 and 6 arrive, masks are applied on export.
- **Blend modes** are a fixed list (normal, multiply, screen, overlay, darken, lighten, dodge,
  burn, hard and soft light, difference, colour, luminosity, hue, saturation, add). Our modes
  outside that list are written as normal, with a warning.

So OpenRaster is the everyday bridge to Krita and back for texture and concept work, and EXR is
the bridge for render paint-overs.

## 4. The tiers

The order follows the goal in section 0: first working with pieces, then the trip to the render
and back, then the familiar drawing tools. Layers come first only as far as the pieces need them.

### Tier 0 🧱 Foundations

Prototype only, nothing ships.

- Layer stack stored and read from C++, with an RNA view for the UI and for scripts.
- Flatten: active layer redirect, and a flat image that updates while a stroke is running.
- A layer drawn with a pending transform, moved with the gizmo, at full frame rate.
- Measure: 4K and 8K, byte and float, 5 and 30 layers. This decides between the plain and the
  cached flatten (section 5.1).
- Undo test: stroke, add layer, move layer, stroke, reorder, undo all the way back.
- Check that a layered UDIM image works (each layer is then a tiled image with the same tiles).

Exit check: painting on layer 3 of 10 at 4K feels the same as painting on a single image, and
dragging a 4K photo layer with the gizmo is smooth.

### Tier 1 ✋ Pieces: layers, drop, gizmo, cut

The heart of the plan. One release, because none of these is useful without the others.

**Layers, the part the pieces need**

- **Layers panel** in the Image Editor sidebar, laid out like the Grease Pencil Layers panel: list
  with eye, lock, name, thumbnail, drag to reorder. Opacity and blend mode above the list.
- New, duplicate, delete, merge down, flatten, clear, alpha lock.
- `Image > New` gets a "Layered" checkbox. Any ordinary image can be converted to a layered one
  and back. Painting on an ordinary image stays exactly as it is.
- The 3D viewport Texture Paint slot can point at a layered image. The stroke there goes to the
  active layer, and the model shows the flat result. So a texture is painted in the Image Editor
  with layers and seen on the model at the same time.

**Bring pictures in**

- **Drop a file** on a layered image: it becomes a new layer under the cursor, with the gizmo on
  it. Drop on an ordinary image shows a small dialog: `Open`, or `Add as Layer` (which converts
  the image to a layered one first). A modifier key skips the dialog. Same for image assets from
  the Asset Browser, so a folder of photo cut-outs works as a bashing library.
- **Paste** (`Ctrl V`) makes a layer, not a separate "Clipboard" image. A screenshot or a copy
  from a browser lands straight on the canvas.

**Move them**

- **Layer transform tool**: move, rotate, scale, flip, with the existing 2D gizmo, plus
  **perspective** by dragging the four corners. Perspective is what makes a photo sit on a wall
  or a floor, so it is part of this tier and not an extra.
- Clicking a pixel with the tool picks the layer under the cursor, so pieces are grabbed
  directly, without going to the list.
- The transform is **kept as numbers** on the layer and shown live. Nothing is resampled until
  `Apply Transform`, a merge, or a stroke on that layer. A photo can be moved ten times without
  getting soft.
- Number fields in the panel. Fit to canvas, fill canvas, centre.

**Cut them**

- Box and lasso select with three results: **cut to new layer**, **copy to new layer**, delete.
  This is the least selection that makes bashing possible: take the tree out of the photo, leave
  the sky. Selections that every brush respects come in Tier 6.
- An **Erase tool** with soft brushes, to blend a piece into what is under it.
- Quick colour match on a layer as plain operators: hue and saturation, brightness and contrast,
  levels, invert. They change the pixels. Adjustment layers that stay editable are Tier 6.

### Tier 2 🔁 Render Round Trip

**Pull from the render**

- **`Pull Render`** (called `Paint Over Render` in the first prototype) in the Layer menu and the tool
  shelf, see 4.2 for what it does with a layered image shown. For a new image it:
  1. copies the shown picture into a new layered image as a locked **reference layer** "Render",
  2. adds an empty layer "Paint" above it and makes it active,
  3. switches the editor to that image in paint mode with a brush ready.
- **`Pull Viewport`** (and the 3D View header button Paint Over) does the same from a viewport snapshot. The code for
  the snapshot exists in `Image from View`.
- The image remembers scene, camera and frame. **`Refresh Render Layer`** replaces only the
  reference layer after a new render. The paint stays.
- Options: which pass to copy (combined by default), and "also bring passes as layers" for AO,
  mist or an object matte, hidden by default.
- Colour: renders are scene-linear float. The painting stays float and is shown through the same
  view transform as the render, so colours do not shift when the button is pressed.

**Push back into the render**

A reference layer is seen in the editor but left out of the flat result (section 3.1). So the
flat image is the paint alone, with transparency. That makes the way back simple:

- **`Composite Over Render`**: one button adds an Image node with the painting and an Alpha Over
  after the render layers in the compositor. From then on every render comes out with the paint
  on top. Change the lighting, render again, the paint is still there. Nothing to redo.
- **`Show in Camera`**: one button puts the painting on the scene camera, in front, with an
  opacity slider. It updates while you paint, and because it is the paint alone, the live 3D
  scene shows through underneath. This is the painting "cast" into the viewport.
- **Per layer**: the same two buttons in the layer's right-click menu, `Composite Layer Over
  Render` and `Show Layer in Camera`. They send that one layer by itself. A layer is an ordinary
  image, so this needs nothing new. Useful when only the fog, or only the sky, should go back.
- `Save a Copy` with the reference included gives the full picture as a file.

Stills first. The paint sits over every frame of a locked-off shot, which is already useful.
Paint that changes per frame is not in this plan.

### Tier 3 ✏️ Draws Like Grease Pencil

Someone who knows Grease Pencil draw mode should find the same tools in the same places, with the
same keys, when painting on an image. Today the two differ:

| | Grease Pencil draw mode | Image paint today |
|---|---|---|
| Tools | Draw, Erase, Fill, Trim, Eyedropper, Line, Polyline, Arc, Curve, Box, Circle | Draw, Blur, Smear, Clone, Fill, Mask |
| Layers | Panel with opacity, blend, masks, transform, adjustments, groups | None |
| Select | Tweak, box, circle, lasso | None |

- Add to image paint: **Line, Polyline, Arc, Curve, Box, Circle** (drawn with the active brush),
  **Eyedropper** as a tool. Erase arrives in Tier 1.
- Same tool order in the toolbar, same icons where the tool is the same. Hotkeys are a separate
  question (open decision 12).
- Same header layout: brush, colour, radius and strength in the same order as Grease Pencil.
- Smooth stroke (stabiliser) reachable from the header as in Grease Pencil.
- Blur, Smear and Clone stay. They are what an image has and strokes do not.

This tier is UI and operators around the existing brush code. It covers tools and layout only
(decision 9). How the stroke itself feels (smoothing, pressure response) is brush engine work and
not part of this plan.

### Tier 4 🎥 Camera Planes

- **Layers to Camera Planes.** Each visible layer becomes a plane, parented to the camera and
  sized to fill its frame at its distance. Options:
  - **Near** and **Far**: the distance of the first and the last plane from the camera. The
    layers are spread between them in stack order, top layer nearest.
  - **Bias**: a slider from -1 to 1. At 0 the planes are evenly spaced. Towards 1 they bunch up
    at the far end, with wide gaps near the camera. Towards -1 they bunch up near the camera.
    The planes move live while the slider is dragged, and each plane rescales to keep filling
    the frame.
  - Material: emission with alpha, so it looks the same as the painting.
  - Later: **from the render depth**, where each layer goes to the typical depth of the render
    under its painted pixels.
- Each plane uses the layer's own image, so painting in the Image Editor, or straight on the
  plane in the 3D view, updates both. The planes are real objects, so they are in the render,
  behind and in front of scene objects. Unparent them and move the camera and you have a 2.5D
  matte painting with parallax.
- The plane sizing code exists in `Import Images as Planes`. Parenting and spacing are new.

### Tier 5 💾 Layer Files and Depth

- Export and import of OpenRaster (section 3.4), then multilayer EXR.
- Import of Photoshop PSD as a layered image, and later the native files of Krita and GIMP
  (section 4.3).
- Layer groups, clipping to the layer below, layer masks.
- Crop tool and canvas resize that act on all layers.
- Image selectors fold layer images under their parent (section 5.4).

### Tier 6 🏔️ Selections, Projection, Adjustments

- Full selections: rectangle, ellipse, lasso, by colour, stored as a mask. Every brush and fill
  respects them. Moving selected pixels lifts them into a floating layer.
- Adjustment layers that stay editable (levels, hue and saturation, curves).
- Camera projection of the painting onto scene geometry, for camera moves that planes cannot
  survive. See below.

#### Project onto geometry

Recipe from the maintainer, 27 November 2026. One button, **`Project Painting onto Scene`**, does
three things:

1. **Make a camera UV map** on every mesh that is in the camera frame. A new UV map with a fixed
   name (for example `PaintOver`), next to the UV maps the mesh already has. Those are not touched.
2. **Fill it by projecting from the camera**, with what we already ship: the camera UV project
   Geometry Nodes asset from the default library, applied, or `Project from View` with camera
   bounds (`uvedit_unwrap_ops.cc:3568`).
3. **Add the painting to every material on those meshes.** One shared node group goes in before
   the material output. It reads the painting through the `PaintOver` UV map and blends it over
   the material as emission, so the paint looks as painted and takes no light. The blend follows
   the paint's own transparency, so unpainted areas keep their material.

**One control for all of it.** The blend amount sits inside the shared node group. Every material
uses the same group, so one slider in the Layers panel fades the paint in and out on the whole
scene. `Remove Projection` takes the group out of all materials and deletes the UV maps again.

Everything this makes is plain Blender data (a UV map, a node group, an image), so the file
renders the same in vanilla Blender.

Things the build has to deal with:

| Problem | Why | Answer |
|---|---|---|
| Paint goes through objects | A UV projection has no idea what is in front. Back sides and hidden surfaces get the paint too | The node group fades paint out on faces turned away from the camera. Surfaces hidden behind others stay painted. Accepted at first, it only shows when the camera moves far |
| Stretch on large faces | The UV is stored per corner. Across one big polygon a perspective projection bends, the stored UV does not | Subdivide large faces before projecting (the Geometry Nodes asset can do this), or warn |
| Outside the frame | UVs beyond the picture edge would repeat it | The image is set to clip, so nothing shows there |
| A material shared with a mesh outside the frame | That mesh has no `PaintOver` UV map, and would show one stray pixel colour all over | To check in the prototype. Likely answer: give those meshes an empty `PaintOver` map placed outside the picture |
| Moving and deforming objects | An applied UV map sticks to the surface. That is what we want for a still set, and wrong for a walking character | Projection is for the set. Characters are left out by default |
| Cost | One more texture and a blend in every material in frame | Heavy on big scenes, as expected. The slider at 0 can mute the group |

An option for later, if stretch on large faces turns out to hurt: do the projection in the shader
from the camera's position for each pixel. It is exact on any mesh and needs no UV map, but it is
tied to a camera object that must stay where it was.

To do before the design is final: confirm the name and the inputs of the camera UV project asset.
A search of the library files on 27 November 2026 found a `UV Project` group in `G_Primitives.blend`
described as relative to an object, and no asset with "camera" in its name.

## 4.1 🧰 Layer and pixel tools: borrow what artists already know

From the maintainer, 10 December 2026. Other paint programs have layer transform, selection and
filter tools, and we will need them. They are not invented new. Each one copies a tool that already
exists somewhere in Bforartists, so it looks, sits and behaves the same. The tiers in section 4 say
when a tool arrives. This section says what it has to feel like.

| Tool | Behaves like | What that means here | Tier |
|---|---|---|---|
| ✏️ **Shape drawing** (line, box, circle, arc, curve) | Grease Pencil primitives | Drag the shape out, adjust it with a quick gizmo (ends, corners, subdivision), then confirm and it is applied to the layer with the active brush | 3 |
| ✋ **Layer transform** | Grease Pencil layer transform | Move, rotate, scale a whole layer, or only part of it (the selected pixels) | 1 |
| ⭕ **Select pixels** (box, circle, lasso, magic wand, by colour) | 3D View select tools | Same tools, same keys, same add and subtract modifiers. Details below. The selection belongs to the active layer. It can be **isolated** (only this is shown and painted) or **transformed** | 1 minimal, 6 full |
| 🎛️ **Transform gizmo overlay** | Compositor transform gizmos (Transform, Crop, Corner Pin) | The selection, or the whole layer when nothing is selected, gets a gizmo overlay in the editor: handles for move, rotate, scale and the four corners | 1 |
| 🪄 **Filters** | Sculpt mode Mesh Filter and Color Filter, the Vertex Paint colour operators | Global operators on the layer or the selection: blur, sharpen, levels, hue and saturation, brightness and contrast, invert, and so on. Strength by dragging, as the sculpt filters do | 1 basic, 6 full |

**Prototype status of this table (11 December 2026, branch `paint-2027-spike-prototype`)**

| Tool | In the prototype |
|---|---|
| ✋ Layer transform | **Exists for a whole layer.** Tool "Transform Layer" in the tool bar (View and Paint mode), numbers in the tool settings and in the sidebar (Layers > Transform), Apply Transform / Clear Transform / Fit, Fill, Center on Canvas / Flip Horizontal, Vertical in the layer menu, the sidebar and the tool shelf. A layer that is moved, scaled, rotated or of another size is made paintable by Apply Transform (resampled to the canvas, undo is one step). Round 2 added: non-uniform scale (edge handles scale one axis, Stretch to Canvas), Layer to Cursor / Cursor to Layer with the 2D cursor shown in View mode, and the transform shows live on planes, in By Depth and in the ORA export (FINDINGS.md, round 2). Not there: transforming part of a layer (needs a selection), groups (a whole folder), a Local-orientation constrained scale (a constrained scale on a rotated layer uses the canvas axes). Also added in round 2: Move / Rotate / Scale / Transform tools on the real transform system (W / E / R, X / Y constraints, typed values, 2D cursor pivot, one undo step, Auto Apply option), gizmo visibility through the header toggle (FINDINGS.md, round 2) |
| 🎛️ Transform gizmo overlay | **Exists for a whole layer**: the compositor Transform node cage (same gizmo type, handles and colours): move by the centre handle, scale by the corner handles (both axes, Shift keeps the aspect) and the edge handles (one axis), rotate by the handle above. Not there: the four free corners (corner pin), a gizmo for a selection |
| ✏️ Shape drawing, ⭕ Select pixels, 🪄 Filters | Not started |

**How they fit together**

- One rule for scope: a tool acts on the **selection** when there is one, and on the **whole active
  layer** when there is none. This is the same for transform, gizmo and filters.
- Transforms stay as numbers on the layer and nothing is resampled until it has to be (Tier 1,
  "Move them"). Transforming a selection lifts the selected pixels into a floating piece first, so
  the same rule holds for it.
- Isolate is a view state, like Local View in the 3D viewport. It changes nothing in the file.
- The gizmo overlay and the tools are on in View mode and in Paint mode, the same as the Layers panel.

**Pixel selection in full**

From the maintainer, 10 December 2026. What every paint program has, and what ours needs too:

| Part | Behaves like | What it does |
|---|---|---|
| ⭕ Box, circle, lasso | 3D View select tools | Draw the area |
| 🪄 **Magic wand** | Paint programs. Nearest twin here: the Fill tool's threshold | Click a pixel, select the connected area of similar colour. Setting: **Threshold**, and whether it reads the active layer or all visible layers |
| 🎨 **Select by colour** | Select Similar | The same, but everywhere in the layer, connected or not. Same threshold |
| ➕ **Add, subtract, intersect** | 3D View select modes (the Set, Extend, Subtract, Intersect buttons in the tool settings, `Shift` and `Ctrl` while dragging) | Every select tool can add to, take from or cut down the selection |
| ↔️ **Grow, shrink** | Select More and Less (`Ctrl Numpad +` and `-`) | Expand or shrink the selection by pixels |
| 🌫️ **Feather**, **border**, **invert**, **all**, **none** | Select menu entries | Soft edge, outline only, the usual `Ctrl I`, `A`, `Alt A` |
| 〰️ **Dotted outline** | Paint programs ("marching ants") | The selection edge is drawn as a moving dotted line in the editor, in View mode and Paint mode |

- The selection is a greyscale mask, so soft edges and partly selected pixels work. The dotted line
  is drawn where the mask crosses half.
- All of this lives in a **Select** menu in the Image Editor header and as tools in the toolbar,
  with the mode buttons in the tool settings, the same places as in the 3D View.
- A selection can be saved to and loaded from a layer mask (Tier 5), so it survives in the file.

**Filters: live or applied?**

OpenRaster stores pictures, opacity, visibility and blend mode. It has no place for a filter that
stays editable, so a live filter cannot travel in an `.ora` file as a live filter.

| Way | In the `.blend` | In the `.ora` | Verdict |
|---|---|---|---|
| **Operator, applied** | Pixels change. Adjust Last Operation and undo give a second chance | Nothing special, the pixels are just there | First. Simple, always exports |
| **Live filter on the layer** | Stays editable | Baked into the layer's pixels on export. Opened again, it is an ordinary layer | Later (Tier 6), built on the same filter code |

So the filter operators come first and are written so a live version can reuse them. Whether live
filters are wanted at all is open decision 15.

## 4.2 📝 Notes from the first hands-on, 10 December 2026

From the maintainer after trying the prototype build. Decisions are in section 7, the rest is to
keep in mind.

**Words**

- An image is an **image** or a **layered image**. Never "plain".
- `Convert to Layered Image` one way, **`Flatten to Image`** the other way.

**Layered images must be recognisable, without a new mode**

- Layered is a property of the image, not a mode of the editor. A layered image is also a texture
  in the 3D view and the UV editor, and the Layers panel is the same in View and Paint mode.
- Own icon (an image with two sheets), a `Layered` checkbox in `Image > New`, OpenRaster in the
  normal open, import and export entries. Dropping an `.ora` file loads a layered image.
- The header comes first for finding things, the sidebar is secondary and can be closed: layers
  reachable from the header as in Grease Pencil draw mode, Paint Over as an icon with a dropdown in
  the overlay area plus a header menu.

**Pull back what was sent**

After a painting went to 3D as planes, or into the compositor, pulling the render or the composite
back into 2D takes what the artist sees, with the sent painting in it. Since the interface round
(12 December 2026) there is one set of pull operators, **Pull Render, Pull Composite, Pull
Viewport**: with a layered image shown, the picture becomes a new locked reference layer on top of
the stack and an empty Paint layer above it that is active, in one undo step; with any other image,
or none, a new layered image is made from it. Reference layers are never part of the flat, the
planes or the compositor result, so what is pulled is never sent back: the paint cannot be doubled
in 3D, whatever the picture contained. The old rule (a picture that contains the painting starts a
new painting unless asked) and its "New Painting" / "Into Current Painting" variants are gone; the
tooltip says what happens. Limit: in the editor a pulled picture that contains the painting covers
the layers below it (it is opaque), and where the picture is transparent (film transparent) the
paint below shows through a second time.

**Pull Viewport is the 3D View's own picture.** The snapshot is `render.opengl` run in the 3D View
that is in camera view (several: the largest; none in camera view: the largest, looked through the
camera for the snapshot and put back): so its shading mode (Solid, Material Preview, Rendered) and
shading settings are used, overlays are off, and the framing is the camera's. A Solid view with
Color = Material draws the plane materials as grey rectangles (Solid ignores their alpha), so
sending planes switches Solid views to Color = Texture and gives the old colour back when the
planes are removed.

**Where the controls are (interface round, 12 December 2026)**

| Where | What |
|---|---|
| Header centre | active layer dropdown for a layered image (View and Paint mode), placed like the Grease Pencil layer dropdown of the 3D View |
| Header menu **Layer** | New Layer, New Group, Duplicate, Delete, Merge Down / Transform > / Snap > / Add Image as Layer / From 3D (Pull Render, Pull Composite, Pull Viewport, Refresh Render) / Back to 3D (Send to Camera, Send to Compositor, Layers to Planes, their Remove forms) |
| Header, next to Overlays | the Paint Over toggle (shows or hides the painting in 3D; with nothing sent it sends Layers to Planes first) and its popover (icon buttons for the three sends, then the settings of what is sent as a label with indented rows). Options is the far right item |
| Image menu | New Layered above New, Open (also `.ora`), Import OpenRaster, Export OpenRaster, Convert to Layered Image, Flatten to Image |
| Tool shelf tab **Layer** | panels Layer, Transform, Snap, From 3D, Back to 3D, in the order of the menu; the Transform panel is also in the Tools tab |
| Sidebar tab Layers | the Layers panel (list, + - group, specials, up / down, Duplicate, Merge Down, Blend Mode, Opacity, Depth) and the panel Paint Over: the settings only, always shown |

**Sequencer**

- `Paint Over Sequencer`: the sequencer frame into a painting, like Paint Over Render.
- `Send to Sequencer`: the painting as a strip. Image strips read files, so the painting has to be
  written next to the `.blend` and kept up to date. To prototype.

**Filter layers and masks**

| | What | In OpenRaster |
|---|---|---|
| 🪄 **Filter on a layer** | Levels, hue and saturation, curves, blur on one layer, kept editable | Baked into that layer's pixels on export. Clean |
| 🪄 **Adjustment layer** | A layer without pixels that changes everything below it | No place for it. On export the layers below are squashed with it, or it is left out with a warning |
| 🎭 **Layer mask** | A greyscale picture per layer that hides parts of it, painted like a layer | Not in the standard. Baked into the layer's transparency on export, and optionally written as an extra hidden layer so it is not lost |
| ✂️ **Clip to layer below** | The layer shows only where the layer below has paint | Supported (`svg:src-atop`), survives the round trip |

Both have to give the same picture on screen and in the stored image, so each filter is written
twice (graphics card and processor). Per-pixel filters are small. Blur and sharpen need more work.
Order to build: masks and clipping first, filters on a layer second, adjustment layers last.

## 4.3 📂 Other layered file formats

From the maintainer, 11 December 2026. OpenRaster stays the open format for layered work and is
the first one. The others are for moving pictures between programs, in a later tier.

| Format | Program | Direction wanted | Notes |
|---|---|---|---|
| **OpenRaster** `.ora` | Krita, GIMP, MyPaint | Import and export | Tier 1 and 5. Built in the prototype |
| **Multilayer EXR** | Render pipelines | Import and export | When Blender ships its multi-layer image work |
| **Photoshop** `.psd` | Photoshop, and most other paint programs | **Import as layered image.** Part of the base feature, later tier. Export open | Blender opens PSD today as one flat picture. A technical assessment is running (libraries, licence, which features survive) |
| **Krita** `.kra` | Krita | Export, and import if it is cheap | Later tier |
| **GIMP** `.xcf` | GIMP | Export, and import if it is cheap | Later tier |

What to keep in mind:

- Krita and GIMP both open OpenRaster, so the plain case (layers, folders, opacity, blend mode) is
  already covered. Their own files matter for what OpenRaster cannot carry: masks, filters that
  stay editable, and how a folder blends.
- Every format goes through the same door: the normal open, import and export entries and file
  drop, and the result is a layered image. No separate importer panels.
- What a format cannot hold is squashed into pixels on export, with a line in the report saying
  what was squashed. What we cannot read is brought in as pixels where the file has them, and
  named in the report.
- Each format is its own small reader or writer on top of the same layer operators, so adding one
  does not touch the layer code.

**Assessment, 11 December 2026** (scripts and samples in `D:\bfa_wt\paint-spike\tmp_psd`, not in
the repository)

- **PSD import needs no new dependency.** OpenImageIO, which already opens PSD as one flat
  picture, also hands out each layer's pixels with position. It drops visibility, opacity, blend
  mode, folders and non-Latin names. A small reader of the layer records (about 110 lines, standard
  Python only) recovers those. The pair lined up on 24 of 26 sample files, 8, 16 and 32 bit and PSB.
- **Comes across:** layers in order and place, names, opacity, visibility, pass-through folders
  (Photoshop's default, same as ours), 11 blend modes. **As pixels only:** text, shapes, smart
  objects. **Lost, named in the report:** adjustment layers, layer styles, layer masks until we have
  masks, CMYK and Lab documents.
- **PSD export** needs a writer of our own and cannot be tested against Photoshop itself. Costed,
  not planned.
- **Krita `.kra`:** a zip with an XML description and tiled layer data. A writer is small. Worth it
  once we have masks, because OpenRaster cannot carry them. Import is cheap too.
- **GIMP `.xcf`:** a binary format with version quirks and no maintained writer library. GIMP's own
  documentation recommends OpenRaster for exchange. Only on demand.
- Order: OpenRaster, PSD import, multilayer EXR, `.kra` export after masks, PSD export if asked,
  `.xcf` last.
- More blend modes exist in the image code than the layer list shows (Soft Light, Color Dodge and
  Burn, Hue, Saturation, Color, Luminosity and others). Opening them up would also serve PSD.

## 5. The hard parts

### 5.1 Speed while painting

Every dab changes the active layer, and the flat picture has to follow at once.

- **Plain way:** re-blend all layers for the tiles the dab touched. Fine for a few layers.
- **Cached way** (what Krita does): keep one picture of everything below the active layer and one
  of everything above. A dab then costs two blends whatever the number of layers. The caches are
  rebuilt when the active layer or the stack changes.
- **Later:** draw the stack on the GPU in the Image Editor and only flatten on the CPU when another
  user (material, compositor, save) asks for it.

Tier 0 measures the plain way first. The cached way is only built if the numbers ask for it.

Dragging a layer with the gizmo has the same problem in another form: resampling a 4K photo on
the CPU for every mouse move is too slow. While the gizmo is held, the layer is drawn by the GPU
in the Image Editor with its matrix, and the flat image is updated once, on release. The model in
the 3D view and the camera overlay therefore follow on release, not during the drag.

### 5.2 Undo

Strokes use the image tile undo. Stack changes (add, delete, reorder, opacity) are ordinary data
changes. Mixing the two undo systems inside paint mode is a known weak spot in Blender. The plan is
to push stack changes into the same paint undo stack as their own step type, and to prove it in
Tier 0 before any UI is built.

### 5.3 Merges with Blender

- The stroke redirect is three small marked edits in `paint_image_2d.cc`. The rest is new files.
- Blender may refactor painting, and its own layered textures project may arrive one day. Because
  our layers are plain images with custom properties, a converter to whatever Blender ships stays
  possible.

### 5.4 Datablock clutter

Thirty layers are thirty images in every image dropdown. Layer images get a flag in the stack so
the image selectors can fold them under their parent. In vanilla Blender they show as a flat list
with clear names (`Matte_01.Trees`).

## 6. What others have done

Found in a quick search on 27 November 2026. None of these were tested or read for this note.

| Add-on | What it is said to do |
|---|---|
| [Layerify](https://superhivemarket.com/products/layerify) (commercial) | Layers in the Image Editor with a free transform tool, also painting on the model. The closest to this plan |
| [Image Editor Plus](https://blendermarket.com/products/image-editor-plus) | Layers with position, rotation and scale in the Image Editor. Listing dates from 2021 |
| [Paint System](https://extensions.blender.org/add-ons/paint-system/versions/), [HAS Paint Layers](https://extensions.blender.org/add-ons/has-paint-layers/), [Ucupaint](https://digitalproduction.com/2026/11/03/ucupaint-3-blender-texture-painting/) | Layered texturing through material nodes, aimed at painting on models |
| [MattePainter](https://blendermarket.com/products/mattepainter) | Matte painting planes and masks, with the painting done outside Blender |

Blender's own [layered textures design](https://projects.blender.org/blender/blender/issues/68894)
is from 2022, is aimed at PBR materials, and has not shipped.

What an add-on cannot do well, and why this is planned natively: redirect the stroke, flatten at
painting speed, hook into paint undo, and own the drop and the gizmo in the editor.

To do: find the add-on the maintainer remembers, try Layerify and Image Editor Plus, and write an
`anim-rig-07` style survey of what to learn from them.

## 7. ✅ Decisions recorded

From the maintainer, 27 November 2026.

| # | Question | Decision |
|---|---|---|
| 1 | Layers as plain images with custom properties (section 3.1)? | Yes. Files must work in vanilla Blender, with no add-on and without Bforartists |
| 2 | Scope for 2027 | All tiers in 2027 if possible. Tiers 1 to 3 first (draft 3 numbering), Tiers 5 and 6 are the ones that may slip |
| 3 | Where does this sit against the animation campaign? | Separate track |
| 4 | Dropping a picture on the Image Editor | A layer on a layered image. A dialog (Open or Add as Layer) on an ordinary image |
| 6 | Camera planes spacing | Near and Far distance with a Bias slider, so the planes can sit closer together far away or closer together near the camera. Depth placement from the render later |
| 7 | Layered image as the default for `Image > New` in paint mode? | Not until it is stable and tested |
| 8 | What the plan is for | Section 0. Pieces, gizmos and bashing, the trip to the render and back, and drawing like Grease Pencil come before layer extras. The tiers were reordered for this in draft 3 |
| 5 | First layered file format | OpenRaster (section 3.4). Multilayer EXR second |
| 9 | What "like Grease Pencil" covers | Tools and layout only. Not the stroke feel |
| 10 | Getting paint alone back onto the render | Reference layers, yes. Also any single layer can be sent to the compositor or shown over the camera by itself |
| 11 | Selection | Minimal cut (box and lasso to a new layer) in Tier 1, full selections in Tier 6. Selection here means pixels in a layer, or whole layers. There are no strokes to select, this is raster. Selecting strokes stays a Grease Pencil thing |
| 13 | Projection onto geometry (Tier 6) | Camera UV map on the meshes in frame, filled with the shipped camera UV project asset or Project from View, then one shared node group in every material that blends the painting in as emission, with one slider for all |
| 14 | Layer transform, selection, gizmo, shape and filter tools | Needed, as in other paint programs. Each is modelled on a tool Bforartists already has: Grease Pencil shapes and layer transform, 3D View select tools, compositor transform gizmos, sculpt and vertex paint filters (section 4.1). Selection includes magic wand and select by colour with a threshold, add, subtract and intersect, grow and shrink, and a dotted outline. 10 December 2026 |
| 16 | A separate editor mode for layered images? | No. Layered is a property of the image. Recognition comes from the icon, the New dialog, and controls that appear only for layered images (section 4.2). Proposed 10 December 2026, to confirm |
| 17 | Wording | "Image" and "layered image". `Convert to Layered Image`, `Flatten to Image`. 10 December 2026 |
| 18 | Other layered file formats | Photoshop PSD import as a layered image is part of the base feature, in a later tier. Export to the native files of Krita (`.kra`) and GIMP (`.xcf`) also in a later tier (section 4.3). 11 December 2026 |

Still open:

| # | Question | Suggested answer |
|---|---|---|
| 12 | Hotkeys for the new image paint tools: the same as their Grease Pencil twins? | Yes where the key is free in the Image Editor. Not part of decision 9 |
| 15 | Filters that stay live on a layer, although OpenRaster cannot store them? | Operators first. Live filters later, baked into the pixels on OpenRaster export (section 4.1) |

## 4.4 Round 8 decisions (12 December 2026)

- **Pull = render, then copy.** Pull Render / Pull Composite render the current frame first (modal render with progress, Esc cancels and pulls nothing); `use_existing` copies the Render Result as it is. Refresh Render keeps using the newest render.
- **Pulled pictures are display-referred.** What the 3D View / Render Result shows (view transform, look, exposure, gamma, curves of the scene) is what the layer holds ("Save As Render" semantics, 16-bit PNG decode). The painting records the baked view (`bfa_baked_view`);
  sending it back to 3D is exact with a Standard view and a second transform with AgX and others, which the Send buttons say in a warning. Nothing is converted silently.
- **Scaling always acts along the layer's own axes**, in Local and Global orientation, with one cage (the layer's own rectangle). Orientation Global changes the Move axes and arrows only. A true global non-uniform scale needs a shear term in the format (cost in FINDINGS, round 8, point 1), not built.
- **Layer-only interface only for layered images** (poll): Layers tab, Layer shelf tab, Layer menu, layer dropdown, Flatten, Save Layered. What starts layering stays everywhere: New Layered, Convert, Import OpenRaster, Paint Over popover (with the pulls) and Image > From 3D.
- **Save Layered Image / Save Layered Image As...** (OpenRaster) under Save / Save As; the painting remembers its `.ora` file (`bfa_ora_path`). No unsaved-layers state exists.
- Open: multi-selection of layers (point 5), the Image sidebar colour settings of a layered image (greyed because the flat counts as dirty).

New UI strings of round 8: "Save Layered Image", "Save Layered Image As...", "From 3D" (Image sub-menu, existing group label reused), "Pull a picture from 3D" (Paint Over popover label), "Use Existing Render" and its tooltip "Copy the Render Result as it is, without rendering the current frame first",
the new Pull Render / Pull Composite tooltip ("Render the current frame, then copy the picture, as the scene shows it, ..."), the two tooltips of Save Layered Image (As), the Orientation tooltips ("Axes of the Move tool and its arrows. Scale and the cage always follow the layer's own axes", "Move along the axes of the layer: ...", "Move along the axes of the canvas. Scaling still acts along the layer's own axes"),
the error "The scene has no camera to render with", the warning of `_baked_view_note`, the report "Saved layered image: <path>".

## 4.5 Round 10 additions (selection operators, keys)

New UI strings of round 10: "Merge Selected" (Layer menu, shelf tab, specials menu, context menu, sidebar button), operator "Merge Selected Layers" and its tooltip ("Merge the selected layers into the lowest of them, blending them in stack order with their blend modes and opacity. The merged layer keeps the name and the place of the lowest. Not possible when one of them is locked"),
the internal key operator "Layer Key" with its actions ("Delete Layers", "Duplicate Layers", "Group Layers", "Merge Selected Layers", "Select All Layers", "Deselect All Layers"), poll message "Select at least two layers",
reports "Layer '<name>' is locked", "Select at least two layers to merge", "Layer '<name>' is hidden or a reference layer: merging needs visible, non-reference layers", "Layer '<name>' is in a partly transparent group: merging would change the picture. Set the group to full opacity first",
"Layer '<name>' shares an image", "Layer '<name>' differs in size or type from the image (Apply Transform fixes the size)". Existing tooltips (Delete Layer, Duplicate Layer, Move, New Group) were not reworded; they still describe the single layer.
Decisions: operators act on the selected set when no `index` is given; a copy sits right above its source; New Group wraps only with two or more selected nodes; Merge Selected sets the result to Mix at opacity 1 (like Merge Down) instead of keeping the lowest layer's blend mode, which would apply twice.

New UI strings of round 11: warnings "Several layers: uniform scale only", "A negative, zero or tiny scale is not supported: the layers keep their size (use Flip)", reports "No unlocked layer in the selection", "No visible, unlocked layer in the selection", "None of the selected layers has a transform to apply", "None of the selected layers has a transform to clear", "Layer '<name>' cannot be resampled (8-bit layer in a float image or the other way round)"; undo step names "Move Layers", "Rotate Layers", "Scale Layers", "Transform Layers". Decisions: Layer to Cursor with several layers puts the centre of their bounding box on the cursor; Scale of layers with different rotations is uniform only; the cage of several layers has corner and rotate handles only.

New UI strings of round 12: sub-section "Color" of the sidebar Layers panel (plain title) with the labels "Color Space", "Alpha" and "View as Render" (the names of the Image tab's own block); tooltips of the three properties of `image.bfa_layers` ("How the numbers of the painting are read: the encoding of the bytes of an 8-bit painting, the meaning of the values of a float painting. The pixel values do not change, for all layers together", "How the alpha of the painting is read: straight or premultiplied. The pixel values do not change, for all layers together", "Apply the render part of the display transformation when displaying the painting, for all layers together"); disabled-property message "A 32-bit float painting is always Premultiplied" (Alpha of a float painting); undo step name "Color Settings"; internal operator "Dump Button Rectangles" (test support). The Color Space and Alpha lists are the Image's own (no new strings). Decision: the section lives in the Layers tab (sub-panel, closed by default) because the Image tab greys its block while the flat is dirty.

## 4.6 Round 14 additions (Image tab of a layered image, Global scale)

Decision (user, 14 December 2026): **no shear is ever stored.** The file format, the `.ora` file, the signature, the undo descriptions, the planes and the compositor sends are unchanged (FORMAT.md v1.7, one sentence added).

- **Image tab of a layered image shows the painting, not its flat.** `template_image` (Source, size, Float Buffer, Type, Color) is not drawn for a layered image; the hook slot `image_properties` draws a readout (Size, Type, Layers, Saved as: labels) and the options Color Space and View as Render of the painting plus Save Layered Image / Save Layered Image As... The star in the header and the modified-images question stay (the star is right until the user saves).
- **Orientation Global scales along the canvas axes**, also for a rotated layer and for several layers with different rotations (the refusal "Several layers: uniform scale only" stays in Local). A result that is still a rectangle (uniform factor, unrotated layer, quarter turns) stays a plain, non-destructive placement. A result that would be a parallelogram is **applied to the pixels** when the transform ends, with Auto Apply off or on ("skew overrides the setting"); locked layers are never touched. While it runs, the preview is the live sheared layer (a runtime-only shear in the session, never in the ID properties).

New UI strings of round 14: the readout labels "Size", "Type", "Layers", "Saved as", the values "8-bit", "32-bit float", "N (M groups)", "Not saved as layered image"; the header text of a skewing scale "  (skew: will be applied to the pixels)"; the INFO report "Global scale skewed %d layer(s): applied to the pixels"; the warning "Global scale: the skewed layer could not be applied, it keeps its size from before"; the label in the Transform Layer tool settings with Global chosen "Global scale of a rotated layer is applied to the pixels" (plain label, no icon); the Orientation tooltips ("Axes of the layer transform tools: Move, Scale and the cage follow the layer's own axes (Local) or the canvas axes (Global)", "Move and scale along the axes of the canvas. A non-uniform scale of a rotated layer skews it and is applied to the pixels", "The axes of the layer: handles and constraints follow its rotation, Scale acts along its own axes", "The axes of the canvas: the cage is the box around the layer, Scale acts along the canvas axes: a non-uniform scale of a rotated layer skews it and is applied to the pixels"); the Transform Layer tool tooltip gets the same sentence.

New UI strings of round 14, parts C and D: the Reference toggle of the layer tree (two icons: the reference icon when on, the layered-paint icon when off) with the tooltip "Reference: the layer is shown in the editor but left out of the picture (flatten, export, planes) and cannot be painted on. Click to make it a normal paint layer (a locked reference layer is unlocked too); click again to make it a reference"; the header pull buttons (the existing operator names Pull Render, Pull Composite, Pull Viewport, icon only) and their popover "Pull Settings" with the checkbox "Use Existing Render" ("Pull Render and Pull Composite copy the Render Result that exists, without rendering the current frame first. Off: the current frame is rendered, then copied"); the Paint Over popover no longer has the label "Pull a picture from 3D".
