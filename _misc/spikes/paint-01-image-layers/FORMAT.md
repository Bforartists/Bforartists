# Spike layer stack format (version 1)

Shared by every prototype in this folder, Python and C++. It is a spike format, not a final one.

A **layered image** is an ordinary `Image` (the *flat* image: what materials, the compositor and
vanilla Blender see) that carries one custom property group, `bfa_paint`:

```python
flat["bfa_paint"] = {
    "version": 1,
    "active": 1,            # index of the active layer, 0 = bottom
    "count": 3,             # number of layers
    "layers": {             # a group of groups, keys "L000", "L001", ... bottom first
        "L000": {
            "image": <bpy.types.Image>,  # ID pointer. The layer's pixels. Same size as flat in v1
            "name": "Render",
            "visible": 1,        # int 0/1
            "locked": 0,         # int 0/1, strokes refused
            "opacity": 1.0,      # float 0..1
            "blend": 0,          # int, value of IMB_BlendMode (0 = IMB_BLEND_MIX, 1 = ADD, ...)
            "reference": 0,      # int 0/1: seen in the editor, left out of the flat result
            "offset_x": 0,       # int pixels, v1 readers may ignore (treat as 0)
            "offset_y": 0,
        },
        "L001": {...},
    },
}
```

Rules:

- Nested groups keyed `L%03d` are used instead of a list of dicts because ID pointers inside
  nested groups are certain to work. Whether a list of dicts also works is a question for the
  Python spike.
- Layer images are named `<flat name>.<layer name>`.
- Flat result = visible, non-reference layers blended bottom to top over transparent black, each
  with its blend mode and opacity ("over" for mix).
- Alpha follows the buffer type, as Blender stores it: **float buffers are premultiplied, byte
  buffers are straight**. `Image.pixels` of a float image therefore holds premultiplied values.
  (Added after the round trip review: the first draft said "straight over", which is wrong for
  float images and made two prototypes disagree.)
- A new image from `bpy.data.images.new(alpha=True)` is opaque black, not transparent. Empty
  layers must be cleared to (0, 0, 0, 0).
- Generated layer images hold their pixels only in memory. They must be packed, and the flat
  image must keep a user, or a save and reload loses the painting.
- v1 readers may refuse (do nothing) when a layer image differs in size or float/byte type from
  the flat image.
- No DNA changes anywhere in this spike.

## v1.1 optional keys, GPU display only

Per layer, all optional (absent = default). They are read by the Image Editor's GPU drawing only.
The CPU flatten ignores them, so **for a transformed layer the editor display and the flat image
differ** (the flat keeps the layer untransformed at the image origin).

```python
"offset_x": 0,       # pixels in flat image space, int or float. Default placement: the layer's lower left
"offset_y": 0,       #   corner on the flat's origin; the offset moves the layer from there
"scale": 1.0,        # float > 0, about the layer centre
"rotation": 0.0,     # radians, counter-clockwise on screen (y up), about the layer centre
```

Layer images may have a different size than the flat for display. Integer offsets with scale 1 and
rotation 0 sample point-wise (pixel exact); anything else is filtered bilinearly (not mip-mapped).
