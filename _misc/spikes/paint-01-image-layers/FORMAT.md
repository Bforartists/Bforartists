# Spike layer stack format (versions 1, 2 and 3)

Shared by every prototype in this folder, Python and C++. It is a spike format, not a final one.

A **layered image** is an ordinary `Image` (the *flat* image: what materials, the compositor and
vanilla Blender see) that carries one custom property group, `bfa_paint`:

```python
flat["bfa_paint"] = {
    "version": 1,
    "active": 1,            # index of the active layer, 0 = bottom
    "count": 3,             # number of layers
    "signature": "0f3a...", # optional, string: see "v1.2" below
    "layers": {             # a group of groups, keys "L000", "L001", ... bottom first
        "L000": {
            "image": <bpy.types.Image>,  # ID pointer. The layer's pixels. Same size as flat in v1
            "name": "Render",    # display name, optional (default "Layer")
            "visible": 1,        # int 0/1
            "locked": 0,         # int 0/1, strokes refused
            "opacity": 1.0,      # float 0..1
            "blend": 0,          # int, value of IMB_BlendMode (0 = IMB_BLEND_MIX, 1 = ADD, ...)
            "reference": 0,      # int 0/1: seen in the editor, left out of the flat result
            "offset_x": 0,       # int pixels, see v1.1
            "offset_y": 0,
            "depth": 0.0,        # optional float, 0 = automatic: see v1.2
        },
        "L001": {...},
    },
}
```

Rules:

- Nested groups keyed `L%03d` are used instead of a list of dicts because ID pointers inside
  nested groups are certain to work.
- Layer images created by the native operators are named `.<flat name>.<layer name>` (leading dot:
  hidden from image pickers, so a painting shows as one image). The display name is the `name` key
  and is never written back to the datablock name. The older Python prototypes named layer images
  `<flat name>.<layer name>`: readers must not rely on either, the ID pointer is the link.
- Flat result = visible, non-reference layers blended bottom to top over transparent black, each
  with its blend mode and opacity ("over" for mix). The CPU flatten and the GPU drawing of the
  Image Editor use the same formulas and the same placement of transformed layers (v1.1).
- Alpha follows the buffer type, as Blender stores it: **float buffers are premultiplied, byte
  buffers are straight**. `Image.pixels` of a float image therefore holds premultiplied values.
- A new image from `bpy.data.images.new(alpha=True)` is opaque black, not transparent. Empty
  layers must be cleared to (0, 0, 0, 0).
- Generated layer images hold their pixels only in memory. They must be packed, and the flat
  image must keep a user, or a save and reload loses the painting. The native code packs on save
  by itself (the flat and every layer image that is generated, or packed and changed), no add-on
  is needed for that.
- A visible layer must have the same float/byte type as the flat image, else the flat cannot be
  refreshed (reported once).
- No DNA changes anywhere in this spike.

## Reading and writing (C++)

The native code reads and writes the group through one reader and one writer (`stack_read`,
`stack_write`). Python writes it in two places that bypass the native writer: the Layers add-on
writes `opacity` / `depth` into the group while a slider is dragged (`ops.py` `_live_write`, undone
or committed by `image.bfa_layer_set` right after), and its OpenRaster import builds a whole new
group (`stack.py` `_write`, which keeps no unknown keys and no signature). The native reader accepts
what they write:

- Not layered (the image counts as a plain image): no group, `version` is not 1 or 2, `count` outside
  1..512, `layers` or one of the `L%03d` groups missing, or a layer without an `image` ID pointer.
  A null pointer stays as an empty slot.
- Every other value that is missing or has a non-numeric type reads as its default; ints, bools,
  floats and doubles are interchangeable for numeric keys.
- **Unknown keys are preserved**: keys of the group or of a layer group that the writer does not
  know are copied back when the native code rewrites the stack (a newer version, the Python
  add-on's own per-layer data). The `signature` key is dropped
  by every rewrite (a change makes it wrong) and written again only by `pack_stack` (see v1.2).
- **The writer works in place.** `stack_write` keeps the `bfa_paint` and `layers` groups and every `L%03d` group of a
  layer that still exists: it moves such a group to the new position (new key), updates its keys, and frees only
  the groups of removed layers. That is what keeps `BfaPaintLayer` references valid, see "RNA access".
- **`version`** is written by the native writer: 2 when the stack has at least one group, else 1. A reader that
  knows only version 1 then refuses an image with groups (it counts as a plain image) instead of editing it and
  damaging the nesting. A stack without groups stays version 1 and stays editable by old readers. Version 1 stacks
  that already contain groups (written before this rule) are read normally and become version 2 at their next rewrite.

## v1.1 optional keys: layer placement

Per layer, all optional (absent = default). Used by the GPU drawing of the Image Editor **and** by
the CPU flatten, which place a layer the same way (the flat image shows moved, scaled or rotated
layers like the editor does):

```python
"offset_x": 0,       # pixels in flat image space, int or float. Default placement: the layer's lower left
"offset_y": 0,       #   corner on the flat's origin; the offset moves the layer from there
"scale": 1.0,        # float > 0, about the layer centre (X scale, see v1.4 for "scale_y")
"rotation": 0.0,     # radians, counter-clockwise on screen (y up), about the layer centre
```

Shear is never stored (round 14): the placement is offset, scale, `scale_y`, rotation and nothing else. A Global scale of a rotated
layer, which would turn the layer into a parallelogram, is applied to the layer's pixels when the transform ends (the layer then has the
plain placement of Apply Transform); while the transform runs the shear exists only in the session (never in the ID properties, the
version, the signature, the undo descriptions, OpenRaster, planes or the compositor sends).

Layer images may have a different size than the flat for display. Integer offsets with scale 1 and
rotation 0 sample point-wise (pixel exact); anything else is filtered bilinearly (not mip-mapped),
sampled at the centres of the flat's pixels. Strokes are refused on a layer that is moved, scaled
or rotated (they would land somewhere else than the cursor), and so is merging it.

## v1.2 optional keys: depth and signature

```python
"depth": 0.0,        # per layer, float, 0 = automatic
"signature": "...",  # in bfa_paint, string
```

- **depth**: for clients that place layers in space (the Python add-on, 3D views of a stack). No
  native code reads it; it is stored and written back by the native operators so it need not be a
  custom property on the layer image. `image.bfa_layer_set(depth=...)` sets it.
- **signature**: a 16 digit hex string, a hash of the layer image *names*, of every parameter
  that changes the flat result (visibility, reference, blend, opacity, offsets, scale, rotation) in
  stack order, and of a checksum of the *packed bytes* of the flat and of every layer image (0 for
  an image without packed data). Not pointers, so it survives a save. It is written by
  `pack_stack` only: when a file is saved (the save callback), and by the Layers panel's pack
  operator `image.bfa_layers_pack`. `IMAGE_OT_pack` and `Image.pack()` pack the flat without it.
  On load the native code trusts the stored flat picture only when the signature equals the one
  computed from the loaded stack and packed bytes **and** the flat's pixels were saved in the file
  (packed); otherwise the flat is re-blended at once. A layer or the flat that vanilla Blender
  painted and packed has other packed bytes, so it is re-blended too. Vanilla Blender ignores the
  key. A writer that changes the stack without refreshing the flat may leave the key: a mismatch is
  detected, a missing key means "refresh".

## v1.3 optional keys: layer groups

Per entry, all optional (absent = a plain layer at the top level). A stack that contains a group has `version` 2 (see
"Reading and writing"): a reader from before groups does not open it.

```python
"group": 1,        # int 0/1: this entry is a group (folder), not a layer
"level": 1,        # int >= 0: nesting depth, 0 = top level
"expanded": 1,     # int 0/1, groups only: open in the layer list (display state, never changes the picture)
```

- **Storage order.** Entries stay a flat list, bottom first. A group is stored AFTER its children: the children of
  the group at index `g` with level `L` are the entries right before it whose level is above `L` (the block ends at
  `g - 1` and starts at the first index `s` such that every entry in `s .. g-1` has a level above `L`). The first
  entry after a child with a lower level must be its group, exactly one level up. A stack that breaks this (a hand
  edited file, an older build) is repaired locally on reading: walking from the top, a level is clamped to the nearest
  valid one (0 up to one above the innermost open group), so a bad entry moves next to its place and no group is
  turned into a layer or dropped.
- **A group has no pixels.** Its `image` is a null ID pointer (the native writer always stores the key). Python
  cannot store a null ID pointer, so a group written by a script has no `image` key; the native reader accepts that
  for entries with `group` = 1 and the first native rewrite adds the null pointer. A group that carries an image
  anyway is read as a group, the image is ignored.
- **Pass-through groups.** In this round a group is a "pass through" group: its `opacity` is multiplied into the
  opacity of every layer in it, its `visible` = 0 hides all of them, `reference` = 1 makes all of them reference,
  `locked` = 1 locks all of them, nested groups combine the same way (`Stack::effective_params`). The flatten and the
  GPU drawing blend the leaf layers with these effective values. An ISOLATED group (the children blended on their
  own, then the result blended with the group's blend mode and opacity) is not implemented: a group's `blend` is
  stored and ignored. Group opacity therefore equals what a Photoshop pass-through group shows only for Mix layers.
- **Operations.** New layer: above the active layer on its level, or on top inside an active group. Duplicate and
  delete work on the whole group (children included, their images are copied or deleted). Merge down needs two
  leaf layers next to each other at the same level. Move up and down swap with the next sibling (a layer or a whole
  group). The drop of the layer tree and `image.bfa_layer_move_to` move a node (with its children) above, below or
  into another node; the levels of the moved block follow, the active entry follows its node.
- **Active entry.** `active` can point at a group. Strokes are refused with "Active item is a group".
- **Paint target, flatten, lock** use the effective values: a layer in a hidden or locked group is hidden or locked.
- The runtime signature and the stored `signature` mix `group` / `level` only for entries that have them, so a stack
  without groups hashes exactly as before.
- OpenRaster: a group is a nested `<stack>` element with `composite-op="svg:src-over"` and `isolation="auto"`
  (the spec's pass-through group), opacity, visibility, `bfa-expanded`, `bfa-locked`, `bfa-reference`, children inside
  it, top first like everything in `stack.xml`. Reference layers and reference groups are written with
  `visibility="hidden"` (our merged picture leaves them out, other programs would show them otherwise); the extra
  attributes restore them. The active entry has `selected="true"`. On import a group that other programs would blend
  isolated (`isolation` absent or `isolate`) with opacity below 1 or a composite-op other than src-over is imported
  as a pass-through group and reported ("Group 'X' is blended differently than in the file"), and `selected="true"`
  restores the active layer. The ORA import writes its groups the way the native writer does, as far as Python can
  (no null image pointer, see above) and with `version` 2.

## v1.4 optional key: non-uniform scale (`scale_y`), version 3

```python
"scale": 1.2,        # X scale (float > 0), as in v1.1
"scale_y": 0.8,      # optional, Y scale; absent = same as "scale" (uniform)
```

- Scale is in the LAYER's own axes: the layer is scaled first (X by `scale`, Y by `scale_y`, about its centre), then
  rotated by `rotation`, then moved by the offset. A rotated layer with `scale` != `scale_y` is therefore sheared on
  screen, never skewed in its own pixels. Every reader (GPU drawing, CPU flatten, Apply Transform, the cage) uses this
  one order; the sampling matrix is the inverse, `layer_px = S^-1 * R(-rotation) * (flat_px - placed_centre) + centre`.
- A uniform layer never carries the key (the native writer removes it when `scale_y == scale`), so existing files,
  scripts and tests are unchanged. A bad `scale_y` (<= 1e-6, NaN, inf) reads as the X scale.
- **Version 3.** The native writer writes `version` 3 when at least one layer has `scale_y` != `scale` (3 wins over 2
  when the stack also has groups, the rule of v1.3 still holds for readers that know groups). A reader that knows only
  versions 1 and 2 (every build from before this key) counts such an image as a plain one and refuses to edit it instead
  of silently dropping the Y scale (it would write `scale` back and flatten the layer). A stack without a non-uniform
  layer stays at 1 or 2. Readers of this version accept 1 to 3. A Python writer that stores `scale_y` should store
  `version` 3 as well (the native reader does not require it, an old reader would not refuse it).
- `scale_y` is part of the runtime signature and of the stored one only when it differs from `scale` (a uniform stack
  hashes as before).
- RNA: `BfaPaintLayer.scale` is a 2 float vector `(x, y)`. Writing equal values removes `scale_y`. The operator
  `image.bfa_layer_set(scale=..., scale_y=...)`: `scale` alone makes the layer uniform, `scale_y` overrides Y.
- Fit and Fill keep the aspect of the layer pixels (they make the layer uniform). **Stretch** (`mode='STRETCH'`)
  scales both axes independently to cover the canvas exactly (exact for an unrotated layer; a rotated layer is
  stretched by the bounding box of the unscaled layer, which is not pixel exact).
- Adding an image of another size (drop, "Add Image as Layer", `image.bfa_layer_new_from_image`) keeps the image's own
  pixel size: the layer image is not resampled. It is centred on the canvas by `offset_x/y`, and scaled uniformly
  (`scale` = `scale_y`) down to fit inside when it is larger than the canvas on an axis; a smaller one stays 1:1.

## v1.5 tool settings: NOT part of the format any more (12 December 2026)

Orientation and Auto Apply of the layer transform tools were optional root keys `auto_apply` / `orientation` of the `bfa_paint` group in v1.5 of this document. They are TOOL STATE now: Scene properties
(`Scene.bfa_layer_auto_apply`, `.bfa_layer_orientation`, ID system properties of the scene, saved with the file, one setting per scene for every image), so changing them never writes the image. A file that still has the two keys in a
stack keeps them (unknown root keys survive every native rewrite) and nothing reads them. `Image.bfa_layers.auto_apply` / `.orientation` are aliases of the Scene properties for scripts.

## v1.6 optional keys on the flat image (round 8, 12 December 2026)

Plain ID properties of the FLAT image (not of the `bfa_paint` group), none of them is part of the stack signature, so writing them never makes the flat stale and no native rewrite touches them:

- `bfa_ora_path` (string): the OpenRaster file the painting was opened from (Import / Open OpenRaster) or last saved to (Save Layered Image / Save Layered Image As). `//relative` to the .blend when the .blend is saved and the file lies on the same drive, else
  the absolute path. Save Layered Image writes there without a dialog. Absent = the first Save Layered Image asks for a file.
- `bfa_baked_view` (string, written by Pull Render / Composite / Viewport and Refresh Render): the colour management the pulled picture was baked with, `"<display device> | <view transform> | <look> | exposure E gamma G[ | curves]"`. The pulled reference layer holds
  DISPLAY-REFERRED pixels (what the Render Result / 3D View showed, "Save As Render" semantics), not scene-linear ones. Only information for the way back to 3D: with a Standard view and an sRGB display the baked picture goes back exactly (sRGB decode, then the same
  view again); with AgX, a look, exposure or curves the painting is transformed a second time on its way through the scene view (see FINDINGS round 8, point 3).

## v1.7 optional layer key `selected` (round 9)

Round 10 note: the operators on the selection (Delete, Duplicate, Move, New Group, Merge Selected) write the key too: Duplicate sets it on the copies (when
more than one node was copied) and clears it on the sources, New Group and Merge Selected clear it on every entry, Delete leaves it on the survivors. The
description an undo step stores is the whole group, so Ctrl+Z restores the keys with the rest. Nothing else about the key changed.

`selected` (int 1, per layer or group entry, absent = not selected): the layer is selected in the layer list. The active layer counts as selected whatever the key says. A display state like `expanded`: it is not part of the signature, never
marks the flat stale and has no undo step of its own (RNA `BfaPaintLayer.select`). Rewrites keep it; the copies made by Duplicate do not inherit it (round 10: they get it only as the new selection).

## RNA access (no mirror)

`Image.bfa_layers` (`BfaPaintLayers`: `is_layered`, `active_index`, `active`, `layers`) and `BfaPaintLayer` (`name`,
`image`, `visible`, `locked`, `reference`, `opacity`, `blend_mode`, `depth`, `offset`, `scale`, `rotation`,
`is_group`, `expanded`, `level`, `index`, `parent`) are RNA structs whose data pointer is the IDProperty group `L%03d`
of the image (owner = the image). Reads and writes touch the very keys above, so the native operators, the Python add-on
and the UI all see the same data. The properties are not animatable (a keyframe would address a layer by its index).
`layers[i].path_from_id()` is `bfa_layers.layers[i]`: Copy Data Path gives that index path, which is only valid until the
next reorder, and drivers cannot use it for the same reason (the properties are not animatable, such an edit is
refused cleanly). A property edit made through a button is one memfile undo step (the parameters are ID properties);
the stored flat goes out of date by the runtime signature and refreshes lazily.

A `BfaPaintLayer` reference stays valid while its layer exists: new layers, deleting other layers, moves and property
changes rewrite the stack in place, and the reference follows its layer to the new index. It does not survive the
removal of its layer, Flatten to Image, undo, or a file load; such a reference reads defaults and ignores writes
instead of touching freed memory (a new layer allocated at the freed address is taken for the old one).

## The flat picture is refreshed lazily

The editor draws the stack on the GPU, so the flat only has to be right when somebody else reads it.
After a change it is marked out of date and refreshed (a) before the file is saved or autosaved,
(b) before a render starts (on the main thread, in the render operators; for background renders in
the render-init callback), before the image is saved, saved as render, saved as a sequence or
packed, (c) lazily a short time after the last change, by a timer in the editor, (d) immediately in
background mode, where no timer runs. A change of a layer's pixels outside an editor stroke (Python
`pixels` writes, undo) is noticed by a per-layer pixel token: the image buffer's full-update id,
which every whole-buffer write replaces, and its dirty flag, which any edit sets (a token recorded
at the last flatten says "clean", a Python write leaves the buffer "dirty"). A write into the
flat's own buffer is noticed by the flat's full-update id. When an Image Editor is open, a change
notifier makes it check the stacks and request the lazy refresh, so a stale flat refreshes by
itself even when the change did not go through a layer operator. Pixel changes by 3D texture
painting on a layer image itself are not noticed.

Not covered: `bpy.data.libraries.write` (no hook before it), and `Image.copy()` of a layered flat
creates a second flat that shares the same layer images (strip `bfa_paint` from the copy if that
matters). Placement lives in each painting's own stack, Apply and Flip are copy on write for a shared layer image, and (fix round 8) a colour setting changed on one painting is applied to every painting that shares a layer image with it; pixel edits (strokes) still show in both.

Image menu operators that change the pixels of the stored picture (Invert, Flip, Rotate, Resize,
Reload) are refused on a layered image, and so is projection painting in 3D.
