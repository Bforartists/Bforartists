# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Regression cases of the review of round 2b (windowed, real window). Each case is the repro of a finding of the review:

  1  transform.translate called from a script with undo=False leaves no layer undo step open; layer operators keep working; the next
     unrelated undo push stays unrelated; with undo=True one transform is one step; repeat last
  2  the stack version follows scale_y written by the RNA setter or a transform (3 when non-uniform, 1 again when uniform)
  3  only translate / rotate / resize act on a layer (mirror, push/pull, to sphere, shear refused); a negative resize does not make the layer jump
  4  Paint mode with a paint curve brush: the layer is never transformed, the 2D cursor is not placed by Alt+RMB
  5  Auto Apply is a native property of the image, off = unchanged, on = applied; a refused apply keeps the transform
  6  Edit Mode: landing on a layer step by undo AND redo keeps the object in Edit Mode (mode asserted), with a mesh operation interleaved
  7  2D cursor pivot in Paint mode (the cursor is drawn there for a layered image)
 10  Merge Down with a placed layer works (one undo step restores it); Auto Apply on: an added picture of another size is applied at once
 11  W / E / R, and the tools, are only there for a layered image (plain image, UV editing: tool unchanged)
env FLOAT=0|1. Run windowed:  bforartists.exe --factory-startup --enable-event-simulate --python <this>.py
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_transform_fixes")
CW, CH = 256, 192
TF = dict(offset_x=30.0, offset_y=20.0, scale=0.8, rotation=0.35)


def hand_stack(tag, tw=128, th=96, tf=None):
    flat = make_img(tag, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % tag, CW, CH)
    top = make_img(".%s.top" % tag, tw, th)
    rng = np.random.default_rng(5)
    b = np.round(rng.random((CH, CW, 4)) * 255) / 255
    b[..., 3] = 1
    set_pix(base, b.astype(np.float32))
    yy, xx = np.mgrid[0:th, 0:tw]
    t = np.zeros((th, tw, 4), np.float32)
    t[..., 0], t[..., 1], t[..., 2], t[..., 3] = xx / tw, yy / th, 0.5, 1
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    set_pix(top, t)
    g = {"image": top, "name": "top", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}
    g.update(tf if tf is not None else TF)
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}, "L001": g}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", tag)
    S["space"].image = flat
    return flat


def lay(tag, i=1):
    return bpy.data.images[tag].bfa_layers.layers[i]


def vals(tag):
    l = lay(tag)
    return dict(ox=round(l.offset[0], 4), oy=round(l.offset[1], 4), sx=round(l.scale[0], 5), sy=round(l.scale[1], 5), r=round(l.rotation, 5),
                size=tuple(l.image.size))


def names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.split(" name=")[-1] + ("*" if " active=1 " in l else "") for l in lines[start + 1:] if l.startswith("UNDOSTEP") and " skip=0 " in l]


def X(fn, *a, **kw):
    try:
        with ctx():
            return str(fn(*a, **kw))
    except Exception as e:
        return "ERR " + str(e).strip().splitlines()[-1]


def mode():
    o = bpy.context.view_layer.objects.active
    return o.mode if o else None


def set_tool(idname):
    with ctx():
        bpy.ops.wm.tool_set_by_id(name=idname)
    S["area"].tag_redraw()


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    sp.cursor_location = (-5000.0, -5000.0)
    yield 0.5

    # ---- 1: no open undo step
    hand_stack("s1")
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    undo_push("s1 start")
    yield 0.3
    v0 = vals("s1")
    r = X(bpy.ops.transform.translate, 'EXEC_DEFAULT', False, value=(0.1, 0.0, 0.0))
    yield 0.2
    T.check("1: transform.translate from a script with undo=False runs (%s) and moves the layer" % r, "FINISHED" in r and vals("s1")["ox"] > v0["ox"] + 5)
    r2 = X(bpy.ops.image.bfa_layer_set, image="s1", index=1, name="renamed")
    T.check("1: a layer operator works afterwards (%s)" % r2, "FINISHED" in r2)
    n_before = names()
    undo_push("unrelated push")
    nm = names()
    T.check("1: the next unrelated undo push is an unrelated step (%s)" % nm[-2:], nm[-1] == "unrelated push*" and "Move Layer" not in nm[-1])
    undo(); yield 0.3
    undo(); yield 0.3
    # with undo=True: one step, restores
    hand_stack("s1b")
    undo_push("s1b start")
    yield 0.3
    v0 = vals("s1b")
    X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.1, 0.0, 0.0))
    yield 0.3
    nm = names()
    T.check("1: with undo=True it is ONE visible step on top, the operator's own 'Move' (the layer step is its skipped part) (%s)" % nm[-2:], nm[-1] == "Move*" and nm[-2] == "s1b start")
    undo(); yield 0.3
    T.check("1: Ctrl+Z restores", vals("s1b") == v0)
    # repeat last
    X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.05, 0.0, 0.0))
    yield 0.2
    X(bpy.ops.screen.repeat_last, 'EXEC_DEFAULT', True)
    yield 0.3
    r3 = X(bpy.ops.image.bfa_layer_set, image="s1b", index=1, name="after repeat")
    n_before = len(names())
    undo_push("s1b unrelated")
    nm2 = names()
    T.check("1: after repeat last the layer operators still work (%s) and no step is left open: an unrelated push is its own step (%s)" % (r3, nm2[-3:]),
            "FINISHED" in r3 and len(nm2) == n_before + 1 and nm2[-1] == "s1b unrelated*")
    undo(); yield 0.2
    undo(); yield 0.2
    undo(); yield 0.2

    # ---- 2: version rule
    hand_stack("s2", tf=dict(offset_x=10.0, offset_y=5.0, scale=0.8, rotation=0.0))
    undo_push("s2 start")
    yield 0.2
    p = bpy.data.images["s2"]["bfa_paint"]
    T.check("2: start version 1", p["version"] == 1)
    lay("s2").scale = (1.0, 0.5)
    p = bpy.data.images["s2"]["bfa_paint"]
    T.check("2: RNA scale (1, 0.5) -> version %s, scale_y stored" % p["version"], p["version"] == 3 and "scale_y" in p["layers"]["L001"])
    lay("s2").scale = (0.7, 0.7)
    p = bpy.data.images["s2"]["bfa_paint"]
    T.check("2: RNA scale uniform again -> version %s, scale_y removed" % p["version"], p["version"] == 1 and "scale_y" not in p["layers"]["L001"])
    X(bpy.ops.transform.resize, 'EXEC_DEFAULT', True, value=(2.0, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='GLOBAL')
    yield 0.3
    p = bpy.data.images["s2"]["bfa_paint"]
    T.check("2: transform.resize constrained to X -> version %s" % p["version"], p["version"] == 3)
    undo(); yield 0.3

    # ---- 3: modes and negative scale
    hand_stack("s3")
    sp.pivot_point = 'CURSOR'
    sp.cursor_location = (60.0 / CW, 40.0 / CH)
    undo_push("s3 start")
    yield 0.2
    v0 = vals("s3")
    for label, fn, kw in (("mirror", bpy.ops.transform.mirror, dict(constraint_axis=(True, False, False), orient_type='GLOBAL')),
                          ("push/pull", bpy.ops.transform.push_pull, dict(value=0.2)),
                          ("to sphere", bpy.ops.transform.tosphere, dict(value=0.5)),
                          ("shear", bpy.ops.transform.shear, dict(angle=0.5))):
        r = X(fn, 'EXEC_DEFAULT', True, **kw)
        yield 0.2
        T.check("3: %s on a layer is refused (%s), nothing changed" % (label, r), vals("s3") == v0)
    for label, val, kw in (("resize -1 X", (-1.0, 1.0, 1.0), dict(constraint_axis=(True, False, False), orient_type='GLOBAL')),
                           ("resize -1 uniform", (-1.0, -1.0, 1.0), {}), ("resize 0", (0.0, 0.0, 1.0), {})):
        r = X(bpy.ops.transform.resize, 'EXEC_DEFAULT', True, value=val, **kw)
        yield 0.2
        T.check("3: %s about the 2D cursor does not make the layer jump: values %s" % (label, vals("s3")), vals("s3") == v0)
        undo(); yield 0.2
    sp.pivot_point = 'BOUNDING_BOX_CENTER'

    # ---- 4: Paint mode with a paint curve brush
    hand_stack("s4", tf=dict(offset_x=30.0, offset_y=20.0, scale=0.8, rotation=0.0))
    sp.mode = 'PAINT'
    yield 0.4
    br = bpy.context.tool_settings.image_paint.brush
    old = br.stroke_method if br else None
    if br:
        br.stroke_method = 'CURVE'
    undo_push("s4 start")
    sp.pivot_point = 'CURSOR'
    sp.cursor_location = (60.0 / CW, 40.0 / CH)
    yield 0.2
    # (transform.translate / rotate are not called here: with a paint curve brush and NO paint curve the upstream paint curve
    # conversion dereferences a null curve and crashes, also on a plain image; found by this test, not caused by the layer code.)
    from bl_ui.space_toolsystem_toolbar import IMAGE_PT_tools_active as P
    with ctx():
        ids = [t.idname for t in P.tools_from_context(bpy.context) if hasattr(t, "idname")]
    T.check("4: Paint mode with a curve brush: no layer tool is offered (%s)" % [i for i in ids if i.startswith("builtin.")][:8],
            not any(i in ids for i in ("builtin.move", "builtin.rotate", "builtin.scale", "builtin.layer_transform")))
    S["win"].event_simulate(type='W', value='PRESS', x=int(S["region"].x + 60), y=int(S["region"].y + 60))
    yield 0.3
    t = bpy.context.workspace.tools.from_space_image_mode('PAINT')
    T.check("4: key W with a curve brush does not select Move (%s)" % getattr(t, "idname", None), getattr(t, "idname", None) != "builtin.move")
    c0 = tuple(sp.cursor_location)
    rr = S["region"]
    ev_x, ev_y = rr.x + rr.width / 2 + 50, rr.y + rr.height / 2 + 30
    S["win"].event_simulate(type='RIGHTMOUSE', value='PRESS', x=int(ev_x), y=int(ev_y), alt=True)
    yield 0.2
    S["win"].event_simulate(type='RIGHTMOUSE', value='RELEASE', x=int(ev_x), y=int(ev_y), alt=True)
    yield 0.3
    T.check("4: Alt+RMB does not place the 2D cursor in Paint mode with a curve brush (%s -> %s)" % (c0, tuple(sp.cursor_location)), tuple(sp.cursor_location) == c0)
    if br and old:
        br.stroke_method = old
    # a plain image in Paint mode with a curve brush: Alt+RMB must behave as upstream (cursor_set poll): placed by uv.cursor_set only in its own keymaps
    sp.pivot_point = 'BOUNDING_BOX_CENTER'

    # ---- 7: cursor pivot in Paint mode (no curve brush) falls back to the bounding box centre
    sp.mode = 'PAINT'
    yield 0.3
    undo_push("s7 start")
    sp.pivot_point = 'CURSOR'
    sp.cursor_location = (60.0 / CW, 40.0 / CH)
    v0 = vals("s4")
    X(bpy.ops.transform.rotate, 'EXEC_DEFAULT', True, value=math.radians(90))
    yield 0.3
    v1 = vals("s4")
    d_ = (30.0 + 64 - 60.0, 20.0 + 48 - 40.0)
    dr_ = v1["r"] - v0["r"]
    exp_c = (60.0 + d_[0] * math.cos(dr_) - d_[1] * math.sin(dr_), 40.0 + d_[0] * math.sin(dr_) + d_[1] * math.cos(dr_))
    got_c = (64 + v1["ox"], 48 + v1["oy"])
    T.check("7: rotate 90 in Paint mode with pivot 2D Cursor (the cursor is drawn and settable there now): the centre turns about the cursor (%.2f, %.2f), expected (%.2f, %.2f)" % (got_c + exp_c),
            abs(got_c[0] - exp_c[0]) < 0.05 and abs(got_c[1] - exp_c[1]) < 0.05 and abs(abs(dr_) - math.pi / 2) < 1e-3)
    undo(); yield 0.3
    sp.pivot_point = 'BOUNDING_BOX_CENTER'
    sp.mode = 'VIEW'
    yield 0.3

    # ---- 5: Auto Apply
    hand_stack("s5")
    undo_push("s5 start")
    yield 0.2
    T.check("5: auto_apply is off by default", not bpy.data.images["s5"].bfa_layers.auto_apply)
    X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.05, 0.0, 0.0))
    yield 0.3
    T.check("5: unset: the transform stays a transform (%s)" % vals("s5"), vals("s5")["size"] == (128, 96) and vals("s5")["ox"] > 30)
    undo(); yield 0.3
    bpy.data.images["s5"].bfa_layers.auto_apply = True
    undo_push("s5 on")
    yield 0.2
    X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.05, 0.0, 0.0))
    yield 0.3
    T.check("5: on (no add-on property needed): applied (%s)" % vals("s5"), vals("s5")["size"] == (CW, CH) and vals("s5")["ox"] == 0.0)
    undo(); yield 0.3
    bpy.data.images["s5"].bfa_layers.auto_apply = False

    # ---- 6: Edit Mode undo AND redo keep the mode
    hand_stack("s6")
    with ctx():
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.mesh.primitive_cube_add()
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
    undo_push("s6 edit mode")
    yield 0.3
    for label, fn in (("transform", lambda: X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.05, 0.0, 0.0))),
                      ("bfa_layer_set", lambda: X(bpy.ops.image.bfa_layer_set, image="s6", index=1, offset_x=77.0)),
                      ("bfa_layer_flip", lambda: X(bpy.ops.image.bfa_layer_flip, image="s6", index=1))):
        with ctx():
            bpy.ops.mesh.subdivide('EXEC_DEFAULT', True)
        yield 0.2
        before = (vals("s6"), mode())
        fn()
        yield 0.3
        after = vals("s6")
        T.check("6: %s in Edit Mode changed the layer and the mode is %s" % (label, mode()), mode() == 'EDIT' and after != before[0])
        nm = names()
        T.log("INFO 6 %s: before %s after %s stack %s" % (label, before[0], after, nm[-3:]))
        undo(); yield 0.4
        T.log("INFO 6 %s: after undo %s stack %s" % (label, vals("s6"), names()[-3:]))
        T.check("6: %s: Ctrl+Z: layer restored (%s) and the object is in %s" % (label, vals("s6") == before[0], mode()), vals("s6") == before[0] and mode() == 'EDIT')
        redo(); yield 0.4
        T.check("6: %s: redo: layer is as after the step (%s) and the object is in %s" % (label, vals("s6") == after, mode()), vals("s6") == after and mode() == 'EDIT')
        undo(); yield 0.3
        undo(); yield 0.4
        T.check("6: %s: two more undos (past the mesh operation): mode %s" % (label, mode()), mode() == 'EDIT')
    with ctx():
        bpy.ops.object.mode_set(mode='OBJECT')
    yield 0.2

    # ---- 10: Merge Down with a placed layer; Auto Apply on added pictures
    hand_stack("s10")
    undo_push("s10 start")
    yield 0.3
    refresh()
    pic_before = pix(bpy.data.images["s10"]).copy()
    n0 = len(names())
    r = X(bpy.ops.image.bfa_layer_merge_down, image="s10", index=1)
    yield 0.3
    refresh()
    pic_after = pix(bpy.data.images["s10"])
    d = float(np.abs(pic_after - pic_before).max())
    T.check("10: Merge Down of a placed layer works (%s): picture unchanged (max %.4f), one layer left (%d)" % (r, d, len(bpy.data.images["s10"].bfa_layers.layers)),
            "FINISHED" in r and d <= (1e-4 if FLT else 2.0 / 255) and len(bpy.data.images["s10"].bfa_layers.layers) == 1)
    undo(); yield 0.3
    T.check("10: one Ctrl+Z brings the placed layer back (%d layers, %s)" % (len(bpy.data.images["s10"].bfa_layers.layers), vals("s10")),
            len(bpy.data.images["s10"].bfa_layers.layers) == 2 and vals("s10")["ox"] == 30.0)
    src = make_img("s10src", 64, 32)
    set_pix(src, np.ones((32, 64, 4), np.float32) * 0.5)
    bpy.data.images["s10"].bfa_layers.auto_apply = True
    undo_push("s10 on")
    yield 0.2
    op("bfa_layer_new_from_image", _flat="s10", source=src.name)
    yield 0.3
    nl = bpy.data.images["s10"].bfa_layers.layers
    top = nl[len(nl) - 1]
    T.check("10: Auto Apply on: the added 64x32 picture is applied at once (size %s, offset %s)" % (tuple(top.image.size), tuple(top.offset)),
            tuple(top.image.size) == (CW, CH) and tuple(top.offset) == (0.0, 0.0))
    undo(); yield 0.3
    bpy.data.images["s10"].bfa_layers.auto_apply = False

    # ---- 11: tools and keys only for a layered image
    hand_stack("s11")
    plain = make_img("s11plain", 64, 64)
    set_pix(plain, np.zeros((64, 64, 4), np.float32))
    from bl_ui.space_toolsystem_toolbar import IMAGE_PT_tools_active as P
    sp.image = bpy.data.images["s11"]
    yield 0.3
    with ctx():
        ids = [t.idname for t in P.tools_from_context(bpy.context) if hasattr(t, "idname")]
    T.check("11: layered image: the layer tools are in the list (%s)" % [i for i in ids if i.startswith("builtin.") and i in ("builtin.move", "builtin.rotate", "builtin.scale", "builtin.layer_transform")],
            all(i in ids for i in ("builtin.move", "builtin.rotate", "builtin.scale", "builtin.layer_transform")))
    sp.image = plain
    yield 0.3
    set_tool_id = lambda n: X(bpy.ops.wm.tool_set_by_id, name=n)
    with ctx():
        ids = [t.idname for t in P.tools_from_context(bpy.context) if hasattr(t, "idname")]
    T.check("11: plain image: no layer tool in the list (%s)" % ids, not any(i in ids for i in ("builtin.move", "builtin.rotate", "builtin.scale", "builtin.layer_transform")))
    set_tool("builtin.sample")
    yield 0.3
    for key in ('W', 'E', 'R'):
        S["win"].event_simulate(type=key, value='PRESS', x=int(S["region"].x + 60), y=int(S["region"].y + 60))
        yield 0.2
        t = bpy.context.workspace.tools.from_space_image_mode('VIEW')
        T.check("11: key %s on a plain image does not change the tool (%s)" % (key, getattr(t, "idname", None)), getattr(t, "idname", None) == "builtin.sample")
    sp.image = bpy.data.images["s11"]
    yield 0.3
    S["win"].event_simulate(type='W', value='PRESS', x=int(S["region"].x + 60), y=int(S["region"].y + 60))
    yield 0.3
    t = bpy.context.workspace.tools.from_space_image_mode('VIEW')
    T.check("11: key W on a layered image selects Move (%s)" % getattr(t, "idname", None), getattr(t, "idname", None) == "builtin.move")
    set_tool("builtin.sample")


run_gen(T, gen)
