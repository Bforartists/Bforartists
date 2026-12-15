# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 8, items 2, 4, 5, 6 (part f), 8: colour settings of the painting.
(a) a Color Settings step stores NO pixel copy (bytes of the undo step = 0), (b) undo / redo with memfile steps in between,
(c) Edit Mode, (d) New Layer / Duplicate inherit the settings and undo + redo of New Layer, Delete and Apply re-create the layer
image with the painting's colour space, alpha mode and view-as-render (item 2; GOFF=1 = Global Undo off, asserted),
(e) a painting made with Image.copy() shares the layer images: its flat changes together with the original (item 5),
(f) a float painting in sRGB exports to ORA with the shown values (item 6), (g) no Alpha property / row (item 8).
env FLOAT=0|1, GOFF=1.
Run: bforartists.exe --factory-startup --enable-event-simulate --python test_fix8_color.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv8 import *

GOFF = os.environ.get("GOFF") == "1"
T = Test("fix8_color" + ("_goff" if GOFF else ""))


def ensure_cube():
    ob = bpy.data.objects.get("Cube")
    if ob is None:
        import bmesh
        me = bpy.data.meshes.new("Cube")
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new("Cube", me)
        bpy.context.scene.collection.objects.link(ob)
    return ob


def setp(prop, value, name="flat"):
    with ctx():
        setattr(fl(name).bfa_layers, prop, value)


def gen():
    setup_editor('VIEW')
    yield 0.5
    T.check("Global Undo as asked", bpy.context.preferences.edit.use_global_undo == (not GOFF), bpy.context.preferences.edit.use_global_undo)
    flt = FLT
    # ---- (a) memory of one Color Settings click (item 4)
    fresh(4, w=512, h=512)
    undo_push("mark a")
    yield 0.3
    setp("view_as_render", True)
    yield 0.3
    dl = dump_lines()
    big = [l for l in dl if "BFA_LAYER_OP" in l and "Color Settings" in l]
    nbytes = int(big[-1].split("bytes=")[1].split()[0]) if big else -1
    T.check("(a) a Color Settings step stores no pixels (bytes == 0)", nbytes == 0,
            "bytes=%d for a %s 512x512 painting of 4 layers: %s" % (nbytes, "float" if flt else "byte", dl[-3:]))
    # the pixels still come back after undo / redo of OTHER steps around it (no pixel record in the colour step)
    h0 = [hsh(l.image) for l in LS()]
    setp("view_as_render", False); yield 0.2
    undo(); yield 0.4
    undo(); yield 0.4
    redo(); yield 0.4
    redo(); yield 0.4
    T.check("(a) the pixels of every layer are untouched by undo / redo of colour steps", [hsh(l.image) for l in LS()] == h0)
    # ---- (b) undo / redo with a memfile step in between
    fresh(3)
    undo_push("mark b")
    yield 0.3
    c0 = colstate()
    setp("colorspace", "Linear Rec.709" if not flt else "sRGB")
    yield 0.3
    c1 = colstate()
    cube = ensure_cube()
    cube.location.x += 2.0
    undo_push("cube moved")
    yield 0.3
    setp("view_as_render", True)
    yield 0.3
    c2 = colstate()
    T.check("(b) colour space changed on every image", len(set(v[0] for v in c1.values())) == 1 and c1 != c0, c1)
    if not GOFF:
        undo(); yield 0.4
        T.check("(b) undo 1 -> state after colour space + cube", colstate() == c1, (colstate(), c1))
        undo(); yield 0.4
        T.check("(b) undo 2 (cube step) keeps the colour space", colstate() == c1, (colstate(), c1))
        undo(); yield 0.4
        T.check("(b) undo 3 -> before the colour space change", colstate() == c0, (colstate(), c0))
        redo(); yield 0.4
        redo(); yield 0.4
        redo(); yield 0.4
    else:
        # Global Undo off: no memfile step for the cube, the two colour steps are the whole history
        undo(); yield 0.4
        T.check("(b) undo 1 -> state after the colour space", colstate() == c1, (colstate(), c1))
        undo(); yield 0.4
        T.check("(b) undo 2 -> before the colour space change", colstate() == c0, (colstate(), c0))
        redo(); yield 0.4
        redo(); yield 0.4
    T.check("(b) redo -> final state", colstate() == c2, (colstate(), c2))
    # ---- (c) Edit Mode
    fresh(3)
    S["space"].image = fl()
    cube = ensure_cube()
    bpy.context.view_layer.objects.active = cube
    with ctx():
        bpy.ops.object.mode_set(mode='EDIT')
    yield 0.4
    undo_push("mark c")
    yield 0.3
    e0 = colstate()
    setp("colorspace", "Non-Color")
    yield 0.3
    e1 = colstate()
    # an Edit Mode step of the mesh (the reviewer's script ran bpy.ops.mesh.subdivide in the Image Editor context, where it made
    # no undo step at all, so its "undo of subdivide" undid the colour step): edit with bmesh, then push the step explicitly
    import bmesh
    bm = bmesh.from_edit_mesh(cube.data)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, 1.0), verts=bm.verts)
    bmesh.update_edit_mesh(cube.data)
    undo_push("edit step")
    yield 0.3
    T.check("(c) an Edit Mode undo step follows the colour step", names()[-1].startswith("edit step"), names()[-3:])
    undo(); yield 0.4
    T.check("(c) Edit Mode: undo of the mesh edit keeps the colour space", colstate() == e1, (colstate(), e1))
    undo(); yield 0.4
    T.check("(c) Edit Mode: undo of the colour step restores it", colstate() == e0, (colstate(), e0))
    T.check("(c) still in Edit Mode", bpy.context.object.mode == 'EDIT', bpy.context.object.mode)
    redo(); yield 0.4
    T.check("(c) Edit Mode: redo brings it back", colstate() == e1, colstate())
    with ctx():
        bpy.ops.object.mode_set(mode='OBJECT')
    yield 0.3
    # ---- (d) inheritance, and re-creation by undo / redo (item 2): Non-Color painting (not the default of either kind)
    target = "Non-Color"
    for mode_label in ("Object", "Edit"):
        fresh(2)
        S["space"].image = fl()
        if mode_label == "Edit":
            cube = ensure_cube()
            bpy.context.view_layer.objects.active = cube
            with ctx():
                bpy.ops.object.mode_set(mode='EDIT')
            yield 0.4
        setp("colorspace", target)
        setp("view_as_render", True)
        yield 0.3
        op("bfa_layer_new", "flat")
        yield 0.3
        new = LS()[-1].image.name
        c = colstate()
        T.check("(d/%s) New Layer inherits colour space and view as render of the painting" % mode_label, c[new] == c["flat"] and c[new][0] == target and c[new][2], c)
        undo(); yield 0.4
        redo(); yield 0.4
        c = colstate()
        T.check("(d/%s) redo of New Layer: the re-created image has the painting's colour space, alpha and view as render" % mode_label,
                c.get(new) == c["flat"] and c[new][0] == target and c[new][2], c)
        op("bfa_layer_delete", "flat", index=1)
        yield 0.3
        undo(); yield 0.4
        c = colstate()
        T.check("(d/%s) undo of Delete: every layer image has the painting's settings" % mode_label, all(v == c["flat"] for v in c.values()), c)
        setl(1, scale=0.5)
        op("bfa_layer_transform_apply", "flat", index=1)
        yield 0.3
        undo(); yield 0.4
        redo(); yield 0.4
        c = colstate()
        T.check("(d/%s) undo / redo of Apply: every layer image keeps the painting's settings" % mode_label, all(v == c["flat"] for v in c.values()), c)
        if mode_label == "Edit":
            with ctx():
                bpy.ops.object.mode_set(mode='OBJECT')
            yield 0.3
    # ---- (d2) the painting was set to Non-Color BEFORE it was made layered: its layer images got the colour space when they were
    # created (the root cause of item 2 was the interop id that a plain copy of the name left behind): undo + redo of a LATER step
    # (New Layer) must not change any layer image
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    f = make_img("flat", 64, 48)
    f.colorspace_settings.name = target
    set_pix(f, gradient(64, 48))
    op("bfa_make_layered", "flat")
    S["space"].image = f
    yield 0.3
    op("bfa_layer_new", "flat"); yield 0.3
    undo(); yield 0.4
    redo(); yield 0.4
    c = colstate()
    T.check("(d2) painting set to %s before it was made layered: undo + redo of New Layer keeps every image in it" % target,
            len(c) == 3 and all(v[0] == target for v in c.values()), c)
    # ---- (e) a second painting sharing the layer images (Image.copy()): item 5
    fresh(2)
    f2 = fl().copy()
    f2.name = "flat2"
    undo_push("copy made")      # Image.copy() makes no undo step by itself
    yield 0.3
    shared = [l.image.name for l in f2.bfa_layers.layers if l.image] == [l.image.name for l in LS() if l.image]
    T.check("(e) premise: the copy shares the layer images of the original", shared)
    nonlinear = "Non-Color"
    setp("colorspace", nonlinear)
    yield 0.3
    cs = colstate("flat")
    cs2 = colstate("flat2")
    T.check("(e) the colour space of 'flat' reached the copy 'flat2' too (flat and layers consistent)",
            cs2["flat2"][0] == nonlinear and all(v[0] == nonlinear for v in cs2.values()), (cs, cs2))
    undo(); yield 0.4
    T.check("(e) one undo puts both paintings and the shared layers back", colstate("flat2")["flat2"][0] != nonlinear and colstate()["flat"][0] != nonlinear, (colstate(), colstate("flat2")))
    # ---- (g) no Alpha property (item 8), new layers inherit the Image's alpha mode
    T.check("(g) Image.bfa_layers has no `alpha_mode` property (the Alpha control was removed)", "alpha_mode" not in fl().bfa_layers.bl_rna.properties.keys())
    fresh(2)
    fl().alpha_mode = 'PREMUL' if not fl().is_float else 'PREMUL'
    op("bfa_layer_new", "flat")
    T.check("(g) a new layer image inherits the alpha mode of the Image", LS()[-1].image.alpha_mode == fl().alpha_mode, (LS()[-1].image.alpha_mode, fl().alpha_mode))
    # ---- (f) float painting set to sRGB, then OpenRaster export (item 6)
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    f = make_img("fp", 16, 16, flt=True)
    px = np.zeros((16, 16, 4), np.float32)
    px[..., 0] = 0.5; px[..., 1] = 0.25; px[..., 2] = 0.1; px[..., 3] = 1.0
    set_pix(f, px)
    op("bfa_make_layered", "fp")
    S["space"].image = f
    yield 0.2
    with ctx():
        f.bfa_layers.colorspace = "sRGB"
    yield 0.2
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "py_layers"))
    from bfa_paint_layers_spike import ora, stack
    T.check("(f) is_linear() looks at the colour space: float + sRGB is not linear", not stack.is_linear(f))
    path = os.path.join(OUT, "fix8_fp.ora")
    with ctx():
        ora.export_ora(f, path)
    import zipfile
    with zipfile.ZipFile(path) as z:
        data = z.read("data/layer0.png")
    p2 = os.path.join(OUT, "fix8_layer0.png")
    with open(p2, "wb") as fh:
        fh.write(data)
    im = bpy.data.images.load(p2)
    q = pix(im)[0, 0]
    T.check("(f) the PNG of a float painting in sRGB holds the shown values (0.5, 0.25, 0.1)",
            abs(q[0] - 0.5) < 0.01 and abs(q[1] - 0.25) < 0.01 and abs(q[2] - 0.1) < 0.01, [round(float(x), 4) for x in q])
    # default float painting (scene linear): still exported through the transfer function (0.5 -> 0.737)
    with ctx():
        f.bfa_layers.colorspace = "Linear Rec.709"
    yield 0.2
    with ctx():
        ora.export_ora(f, path)
    with zipfile.ZipFile(path) as z:
        data = z.read("data/layer0.png")
    with open(p2, "wb") as fh:
        fh.write(data)
    q = pix(bpy.data.images.load(p2, check_existing=False))[0, 0]
    T.check("(f) the same float painting in Linear Rec.709 exports 0.5 as 0.737 (sRGB encoded)", abs(q[0] - 0.7354) < 0.01, [round(float(x), 4) for x in q])
    # import back into a float painting in the default (linear) space: the round trip returns the values
    back = ora.import_ora(path, name="fp_back", float_buffer=True)
    yield 0.3
    T.check("(f) import: the new float painting is in a linear colour space (the PNG values are decoded back)",
            stack.is_linear(back), back.colorspace_settings.name)
    q = pix(back.bfa_layers.layers[0].image)[0, 0]
    T.check("(f) export + import of a float painting returns 0.5 (|diff| < 0.01)", abs(q[0] - 0.5) < 0.01, [round(float(x), 4) for x in q])


run_gen(T, gen)
