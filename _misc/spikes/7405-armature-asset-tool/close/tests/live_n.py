# SPDX-License-Identifier: GPL-2.0-or-later
"""The finishing points in a real window: the stock X-Axis Mirror button is the one mirror control (found by the pixels it changes, then clicked), the status bar, a built
and bound body posed, the guided steps with a sidebar of properties, and two narrow views with the sidebar open (the guide stays inside what is visible and opens only
under the mouse).  run_t.ps1 -Script live_n.py -Tag n -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_t.py")).read().split("def test():")[0])
from bfa_rigging import wizard as W, partedit


def header_pixels():
    w, a = L.area3d()
    r = L.region(a, 'TOOL_HEADER')
    L.send('MOUSEMOVE', 'NOTHING', 700, 300)
    yield L.sleep(0.3)
    r.tag_redraw()
    yield L.sleep(0.8)
    p = L.screenshot("header")
    img = L._load_rgb(p)
    H = img.shape[0]
    return img[H - (r.y + r.height):H - r.y, r.x:r.x + r.width].copy(), r


def views():
    w, a = L.area3d()
    return sorted((a for a in w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.x)


def guides():
    """per 3D View, left to right: (hint or None, left and width of the visible span)"""
    out = []
    for a in views():
        r = L.region(a, 'WINDOW')
        out.append((overlay.HINT.get(r.as_pointer()), overlay.free_span(a, r, whole=False), r))
    return out


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    body_name = body.name
    yield from L.frame_on([body], height_px=420, centre_px=(520, 470))
    P = body_points(body)
    bpy.context.scene.cursor.location = (body.matrix_world.translation.x, 0.0, 0.0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on([bpy.data.objects[body_name]], height_px=420, centre_px=(520, 480))
    rig = bpy.context.edit_object
    L.screenshot("nothing_waits_status")

    # ---- the one mirror control: toggle the setting, see which pixels of the tool settings change, click there
    rig.data.use_mirror_x = False
    off, _r = yield from header_pixels()
    bpy.context.edit_object.data.use_mirror_x = True
    A._redraw()
    on, r = yield from header_pixels()
    d = np.abs(on - off).max(axis=2) > 8
    ys, xs = np.nonzero(d)
    width = int(xs.max() - xs.min()) + 1 if len(xs) else 0
    L.check("one button in the tool settings shows X-Axis Mirror", 0 < width <= 40, changed_width=width, box=[int(xs.min()), int(xs.max())] if len(xs) else None, header_width=r.width)
    if not width:
        return
    at = (int(r.x + (xs.min() + xs.max()) / 2), int(r.y + r.height / 2))
    yield from E.click(at, settle=1.0)
    L.check("a click on the stock button switches it off", not bpy.context.edit_object.data.use_mirror_x)
    yield from E.click(at, settle=1.0)
    L.check("and on again", bpy.context.edit_object.data.use_mirror_x)
    L.send('MOUSEMOVE', 'NOTHING', 700, 300)          # no tooltip in the picture
    yield L.sleep(1.0)
    L.screenshot("tool_settings_stock_mirror")
    yield from drop_tile("arm", rpos(P["arm"]))
    yield from drop_tile("leg", rpos(P["leg"]))
    L.check("drops with the stock button on get both sides", len(A.pending_new()) == 4, parts=[p["label"] for p in A.parts()])
    L.send('MOUSEMOVE', 'NOTHING', 700, 300)
    yield L.sleep(0.8)
    L.screenshot("waiting_assets")

    # ---- Build, then pose the bound body
    yield from E.key('RET', 700, 300)
    yield L.sleep(2.5)
    yield from back()
    rig = bpy.context.edit_object
    L.check("built", rig is not None and len(A.asset_colls(rig)) == 4, colls=rig and [c.name for c in A.asset_colls(rig)])
    rig_name = rig.name
    with L.override():
        bpy.ops.object.mode_set(mode='POSE')
    rig = bpy.data.objects[rig_name]
    body = bpy.data.objects[body_name]
    c0 = L.mesh_coords(body)
    ik = [rig.pose.bones[n] for n in ("ik_hand.L", "ik_hand.R", "ik_foot.L")]
    for pb, delta in zip(ik, ((-0.1, -0.1, 0.35), (-0.25, -0.1, -0.3), (0.05, -0.2, 0.3))):
        side = 1.0 if (rig.matrix_world @ pb.head).x > rig.matrix_world.translation.x else -1.0
        m = pb.matrix.copy()
        m.translation = m.translation + rig.matrix_world.inverted().to_3x3() @ Vector((delta[0] * side, delta[1], delta[2]))
        pb.matrix = m
        bpy.context.view_layer.update()
    moved = max((a - b).length for a, b in zip(L.mesh_coords(body), c0))
    L.check("the bound body follows the pose", moved > 0.1, moved_m=round(moved, 3), controls=[b.name for b in ik])
    yield L.sleep(1.0)
    L.screenshot("built_posed")
    from mathutils import Matrix
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    with L.override():
        bpy.ops.object.mode_set(mode='OBJECT')

    # ---- the guided steps on an armature of one's own: the sidebar holds properties, the strip and the tool settings the buttons
    with L.override():
        arm = bpy.data.armatures.new("Own")
        ob = bpy.data.objects.new("Own", arm)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = (body.matrix_world.translation.x, 0, 0)
        for o in bpy.context.view_layer.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode='EDIT')
        prev = None
        for n, h, t in (("a", (0.22, 0, 1.43), (0.45, 0.02, 1.43)), ("b", (0.45, 0.02, 1.43), (0.68, 0, 1.43)), ("c", (0.68, 0, 1.43), (0.82, 0, 1.43))):
            e = arm.edit_bones.new(n)
            e.head, e.tail = h, t
            if prev is not None:
                e.parent, e.use_connect = prev, True
            prev = e
            e.select = e.select_head = e.select_tail = True
    yield L.sleep(1.0)
    if not tool.tool_on(bpy.context):
        with L.override():
            bpy.ops.wm.tool_set_by_id(name=tool.TOOL_ID)
    with L.override():
        bpy.ops.wm.tool_set_by_id(name=tool.MAKE_ID)          # BFA #7405: making an asset is its own tool now
    yield L.sleep(1.0)
    w, a = L.area3d()
    a.spaces.active.show_region_ui = True
    yield L.sleep(0.6)
    try:
        L.region(a, 'UI').active_panel_category = "Rig"
    except Exception:
        pass
    yield from E.click(button_at("Start"), settle=1.5)
    L.check("guided steps started", W.active(), step=W.WZ.get("step"))
    if not W.active():
        return
    L.screenshot("guided_what")
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    cards = W.cards(a, r)
    t, x, y, cw, ch = next((c for c in cards if c[0] == "arm"), cards[0])
    yield from E.click((int(r.x + x + cw / 2), int(r.y + y + ch / 2)), settle=1.2)
    L.screenshot("guided_bend")
    k = 0
    while W.step() == "bend" and k < 8:
        yield from E.click(button_at("Next"), settle=0.8)
        k += 1
    L.screenshot("guided_attach")          # BFA #7405: the try-out step is gone
    yield from E.click(button_at("Next"), settle=0.8)
    L.check("name step reached by the strip's buttons", W.step() == "name", step=W.step())
    L.screenshot("guided_name")
    yield from E.click(button_at("Leave"), settle=1.2)
    L.check("left", not W.active())
    if partedit.active():          # Leave goes on to Asset details: closed for what follows
        with L.override():
            bpy.ops.bfa_rig.part_cancel()
        yield L.sleep(1.0)

    # ---- two narrow views, the sidebar open in both
    with L.override():
        bpy.ops.object.mode_set(mode='OBJECT')
        for o in bpy.context.view_layer.objects:
            o.select_set(o.name == rig_name)
        bpy.context.view_layer.objects.active = bpy.data.objects[rig_name]
        bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(1.0)
    with L.override():
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.0)
    for a in views():
        a.spaces.active.show_region_ui = True
    for scale in (1.0, 1.25):
        bpy.context.preferences.view.ui_scale = scale
        yield L.sleep(1.2)
        for i in (0, 1):
            L.send('MOUSEMOVE', 'NOTHING', 5, 5)
            yield L.sleep(0.3)
            g = guides()
            h, span, reg = g[i]
            if h is None:
                L.check("scale %s view %d: no guide where it does not fit" % (scale, i), span[1] < 260 * scale, free=span[1])
                continue
            rc = h["rect"]
            to = (int(reg.x + (rc[0] + rc[2]) / 2), int(reg.y + (rc[1] + rc[3]) / 2))
            for dx in (-6, 0):
                L.send('MOUSEMOVE', 'NOTHING', to[0] + dx, to[1])
                yield L.sleep(0.6)
            g = guides()
            opened = [bool(x[0] and x[0]["expanded"]) for x in g]
            L.check("scale %s: only the view under the mouse (%d) opens" % (scale, i), opened == [j == i for j in range(len(g))], opened=opened)
            for j, (h_, span_, reg_) in enumerate(g):
                if h_ is not None:
                    L.check("scale %s view %d: guide inside the visible span" % (scale, j), h_["rect"][0] >= span_[0] - 1 and h_["rect"][2] <= span_[0] + span_[1] + 1,
                            rect=[round(v) for v in h_["rect"]], span=[span_[0], span_[1]])
            L.screenshot("narrow_%d_view%d" % (int(scale * 100), i))
            said = []

            class _Rec:
                def label(self, text="", **kw):
                    said.append(text)
            tool._status_hints(type("H", (), {"layout": _Rec()})(), bpy.context)
            L.log("status", said, "current", A.current() and A.current()["label"], "sel", A.ADJ.get("sel"), "parts", [p["uid"] for p in A.parts()], "rig", A.ADJ.get("rig"))
    bpy.context.preferences.view.ui_scale = 1.0


L.run(test, limit=170.0)
