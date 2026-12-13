# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 12: Color Space, Alpha and View as Render of a layered image (`image.bfa_layers.colorspace / alpha_mode /
view_as_render`), applied to the flat AND every layer image, one layer undo step, pixel values never touched.

 * the enum lists are the Image's own (identical identifiers)
 * setting each property changes the flat and every layer image; the pixel values of the flat and of every layer are exactly
   the same afterwards (only their interpretation changes); one visible undo step per change; undo and redo exact
 * a non-sRGB Color Space changes what the flat DISPLAYS (Image.save_render with the Standard view transform, compared with
   the expected sRGB encoding) and the displayed result returns exactly when the space is set back
 * new layers inherit (New Layer, Duplicate, Add Image as Layer, the Paint Over reference + paint pair)
 * float paintings: Alpha is not editable (always Premultiplied), Color Space and View as Render work

Run (windowed, the undo steps need a window):
    bforartists.exe --factory-startup --enable-event-simulate --python test_layer_color_settings.py   (env FLOAT=0|1)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *
from rv_helpers import hand_stack

T = Test("layer_color_settings")
W, H = 64, 48


def names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.split(" name=")[-1] + ("*" if " active=1 " in l else "") for l in lines[start + 1:]
            if l.startswith("UNDOSTEP") and " skip=0 " in l]


def all_images(flat):
    """The flat plus every layer image of its stack, bottom first."""
    return [flat] + [l.image for l in flat.bfa_layers.layers if l.image is not None]


def settings(im):
    return (im.colorspace_settings.name, im.alpha_mode, bool(im.use_view_as_render))


def pixels_of(flat):
    return [pix(im).copy() for im in all_images(flat)]


def same_pixels(a, b):
    return len(a) == len(b) and all(x.shape == y.shape and bool((x == y).all()) for x, y in zip(a, b))


def srgb_oetf(v):
    v = np.clip(v, 0.0, 1.0)
    return np.where(v <= 0.0031308, 12.92 * v, 1.055 * np.power(v, 1 / 2.4) - 0.055)


def displayed(flat, tag):
    """What the flat shows: Image.save_render (display transform of the scene, Standard view) to an 8-bit PNG, read back
    as the raw bytes / 255."""
    refresh()
    path = os.path.join(TMP, "color_%s_%s.png" % (T.name, tag))
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    flat.save_render(path, scene=sc)
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = 'Non-Color'          # raw bytes
    out = pix(im).copy()
    bpy.data.images.remove(im)
    return out[..., :3]


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW')
    yield 0.5
    flat = hand_stack("col", W, H, 40, 30, dict(opacity=1.0))
    sp.image = flat
    with ctx():
        bpy.ops.image.bfa_layer_new(image="col")
    refresh()
    yield 0.3
    undo_push("start")
    yield 0.2
    layers = flat.bfa_layers

    # ---- the lists are the Image's own
    img_cs = [i.identifier for i in flat.colorspace_settings.bl_rna.properties["name"].enum_items]
    my_cs = [i.identifier for i in layers.bl_rna.properties["colorspace"].enum_items]
    img_al = [i.identifier for i in flat.bl_rna.properties["alpha_mode"].enum_items]
    my_al = [i.identifier for i in layers.bl_rna.properties["alpha_mode"].enum_items]
    T.check("Color Space list = the Image's own (%d entries)" % len(img_cs), img_cs == my_cs and len(my_cs) > 3, "%s vs %s" % (img_cs[:4], my_cs[:4]))
    T.check("Alpha list = the Image's own %s" % my_al, img_al == my_al and len(my_al) == 4)

    ims = all_images(flat)
    T.check("3 layers + the flat = 4 images", len(ims) == 4, [i.name for i in ims])
    default_cs = flat.colorspace_settings.name
    T.check("start: the property reads the flat's value (%s) and every image has the same settings" % default_cs,
            layers.colorspace == default_cs and len({settings(i) for i in ims}) == 1, [settings(i) for i in ims])
    default = settings(flat)
    px0 = pixels_of(flat)
    shown0 = displayed(flat, "start")

    # ---- Color Space (each change pushes its own visible step, no undo_push of the test: scripts get undo too)
    target = next((n for n in (("sRGB",) if FLT else ("Linear Rec.709",)) if n in my_cs), None)
    if target is None:
        T.check("the target colour space exists in the list", False, my_cs[:6])
        return
    n0 = len(names())
    layers.colorspace = target
    yield 0.4
    T.check("Color Space = %s on the flat and on every layer image" % target,
            layers.colorspace == target and all(i.colorspace_settings.name == target for i in ims), [i.colorspace_settings.name for i in ims])
    T.check("other settings untouched", all(i.alpha_mode == default[1] and i.use_view_as_render == default[2] for i in ims))
    refresh()
    T.check("pixel values of the flat and of every layer exactly unchanged", same_pixels(pixels_of(flat), px0))
    T.check("one visible undo step for the change (%s)" % names()[-3:], len(names()) == n0 + 1, "%d -> %d" % (n0, len(names())))
    shown1 = displayed(flat, "changed")
    if FLT:
        # float values are linear by default (displayed encoded); read as sRGB they are shown as they are
        exp0, exp1 = srgb_oetf(px0[0][..., :3]), np.clip(px0[0][..., :3], 0, 1)
    else:
        exp0, exp1 = px0[0][..., :3], srgb_oetf(px0[0][..., :3])
    d0 = float(np.abs(shown0 - exp0).max())
    d1 = float(np.abs(shown1 - exp1).max())
    T.check("displayed result at the start matches the default reading (max diff %.4f <= 1.5/255)" % d0, d0 <= 1.5 / 255)
    T.check("displayed result with %s matches the expected reading (max diff %.4f <= 1.5/255)" % (target, d1), d1 <= 1.5 / 255)
    T.check("displayed result really differs between the two spaces (max %.3f)" % float(np.abs(shown1 - shown0).max()), float(np.abs(shown1 - shown0).max()) > 0.05)
    undo()
    yield 0.4
    flat = bpy.data.images["col"]      # an undo step reloads the datablocks
    layers = flat.bfa_layers
    T.check("undo: every image back to %s" % default_cs, all(settings(i) == default for i in all_images(flat)), [settings(i) for i in all_images(flat)])
    T.check("undo: pixel values exact", same_pixels(pixels_of(flat), px0))
    T.check("undo: displayed result exactly the start one", bool((displayed(flat, "undo") == shown0).all()))
    redo()
    yield 0.4
    flat = bpy.data.images["col"]      # an undo step reloads the datablocks
    layers = flat.bfa_layers
    T.check("redo: every image has %s again" % target, all(i.colorspace_settings.name == target for i in all_images(flat)))
    T.check("redo: pixel values exact", same_pixels(pixels_of(flat), px0))
    T.check("redo: displayed result exactly the changed one", bool((displayed(flat, "redo") == shown1).all()))
    layers = flat.bfa_layers
    layers.colorspace = default_cs                # set back, as a user would
    yield 0.4
    T.check("set back: every image has %s again, displayed result exactly the start one" % default_cs,
            all(i.colorspace_settings.name == default_cs for i in all_images(flat)) and bool((displayed(flat, "back") == shown0).all()))

    # ---- Alpha
    if FLT:
        try:
            layers.alpha_mode = 'STRAIGHT'
            raised = False
        except Exception:
            raised = True
        T.check("float painting: Alpha is not editable (always Premultiplied)", raised and all(i.alpha_mode == 'PREMUL' for i in all_images(flat)), flat.alpha_mode)
        alpha_target = 'PREMUL'
    else:
        alpha_target = 'PREMUL'
        n0 = len(names())
        layers.alpha_mode = alpha_target
        yield 0.4
        T.check("Alpha = Premultiplied on the flat and every layer image", layers.alpha_mode == alpha_target and all(i.alpha_mode == alpha_target for i in all_images(flat)),
                [i.alpha_mode for i in all_images(flat)])
        T.check("Alpha: colour space and View as Render untouched", all(i.colorspace_settings.name == default_cs and not i.use_view_as_render for i in all_images(flat)))
        refresh()
        T.check("Alpha: pixel values exactly unchanged", same_pixels(pixels_of(flat), px0))
        T.check("Alpha: one visible undo step", len(names()) == n0 + 1, "%d -> %d" % (n0, len(names())))
        undo()
        yield 0.4
        flat = bpy.data.images["col"]      # an undo step reloads the datablocks
        layers = flat.bfa_layers
        T.check("Alpha undo: every image Straight again, pixels exact", all(i.alpha_mode == 'STRAIGHT' for i in all_images(flat)) and same_pixels(pixels_of(flat), px0))
        redo()
        yield 0.4
        flat = bpy.data.images["col"]      # an undo step reloads the datablocks
        layers = flat.bfa_layers
        T.check("Alpha redo: every image Premultiplied again, pixels exact", all(i.alpha_mode == 'PREMUL' for i in all_images(flat)) and same_pixels(pixels_of(flat), px0))

    # ---- View as Render
    n0 = len(names())
    layers.view_as_render = True
    yield 0.4
    T.check("View as Render on the flat and every layer image", layers.view_as_render and all(i.use_view_as_render for i in all_images(flat)))
    T.check("View as Render: one visible undo step, pixels exact", len(names()) == n0 + 1 and same_pixels(pixels_of(flat), px0), "%d -> %d" % (n0, len(names())))
    undo()
    yield 0.4
    flat = bpy.data.images["col"]      # an undo step reloads the datablocks
    layers = flat.bfa_layers
    T.check("View as Render undo: off on every image", not any(i.use_view_as_render for i in all_images(flat)))
    redo()
    yield 0.4
    flat = bpy.data.images["col"]      # an undo step reloads the datablocks
    layers = flat.bfa_layers
    T.check("View as Render redo: on for every image, pixels exact", all(i.use_view_as_render for i in all_images(flat)) and same_pixels(pixels_of(flat), px0))

    # ---- new layers inherit the settings of the painting (now: Premultiplied byte / View as Render, and a changed space)
    layers.colorspace = target
    yield 0.4
    want = (target, alpha_target, True)
    ref_before = {i.name for i in all_images(flat)}
    with ctx():
        bpy.ops.image.bfa_layer_new(image="col")
    yield 0.2
    new1 = next(i for i in all_images(flat) if i.name not in ref_before)
    T.check("New Layer inherits %s" % (want,), settings(new1) == want, settings(new1))
    ref_before = {i.name for i in all_images(flat)}
    with ctx():
        bpy.ops.image.bfa_layer_duplicate(image="col", index=1)
    yield 0.2
    new2 = next(i for i in all_images(flat) if i.name not in ref_before)
    T.check("Duplicate inherits %s" % (want,), settings(new2) == want, settings(new2))
    plain = bpy.data.images.new("plain_src", 20, 10, alpha=True, float_buffer=FLT)
    ref_before = {i.name for i in all_images(flat)}
    with ctx():
        bpy.ops.image.bfa_layer_new_from_image(image="col", source="plain_src")
    yield 0.2
    new3 = next(i for i in all_images(flat) if i.name not in ref_before)
    T.check("Add Image as Layer inherits %s" % (want,), settings(new3) == want, settings(new3))
    ref_before = {i.name for i in all_images(flat)}
    with ctx():
        bpy.ops.image.bfa_layer_new_from_image(image="col", source="plain_src", reference=True, locked=True, paint_layer=True, resample=True)
    yield 0.2
    new4 = [i for i in all_images(flat) if i.name not in ref_before]
    T.check("Paint Over pair (reference + paint layer) inherits %s" % (want,), len(new4) == 2 and all(settings(i) == want for i in new4), [settings(i) for i in new4])
    T.check("every image of the painting has the same settings", len({settings(i) for i in all_images(flat)}) == 1, [settings(i) for i in all_images(flat)])
    # the flat is recomputed: its pixels equal the numpy blend (the new layers are empty, the stack is the old one)
    refresh()
    n, m = ref_diff(pix(flat), reference_flat(flat))
    T.check("the flat still equals the blend of its layers (%d px differ, max %.5f)" % (n, m), n == 0 or m <= 1.5 / 255)


run_gen(T, gen)
