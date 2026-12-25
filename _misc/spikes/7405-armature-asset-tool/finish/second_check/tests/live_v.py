# SPDX-License-Identifier: GPL-2.0-or-later
"""Second check: cost of the status bar while idle, stale words after a cancelled shelf drag and after opening a file, mirror end to end, a narrow view without the guide."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_t.py")).read().split("def test():")[0])
from bfa_rigging import tool as T, mirror
from bl_ui.space_statusbar import STATUSBAR_HT_header as SB
N = dict(bar=0, view=0, words=0)
_o1, _o2 = T._status_hints, overlay._draw_strip


def _hints(h, c):
    N["bar"] += 1
    return _o1(h, c)


def _strip(*a, **k):
    N["view"] += 1
    return _o2(*a, **k)


T._status_hints, overlay._draw_strip = _hints, _strip


def shown():
    """is what the status bar shows now what a redraw would show? (pixels that a redraw changes)"""
    p = L._load_rgb(L.screenshot("bar_a")).copy()
    for a in bpy.context.window_manager.windows[0].global_areas if hasattr(bpy.context.window_manager.windows[0], "global_areas") else ():
        a.tag_redraw()
    ws = bpy.context.window_manager.windows[0].workspace
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
        ws.status_text_set(SB.draw if SB.draw is not SB._draw_orig else None)          # with a window: tags the redraw
    yield L.sleep(0.8)
    q = L._load_rgb(L.screenshot("bar_b"))
    return int((np.abs(p[-20:, :900] - q[-20:, :900]).max(axis=2) > 8).sum()), int((np.abs(p[:20, :900] - q[:20, :900]).max(axis=2) > 8).sum())


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    yield from L.frame_on([body], height_px=520, centre_px=(520, 400))
    P = body_points(body)
    bpy.context.scene.cursor.location = (body.matrix_world.translation.x, 0.0, 0.0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on([body], height_px=520, centre_px=(520, 420))
    bpy.context.edit_object.data.use_mirror_x = True
    yield L.sleep(1.0)
    L.check("status bar shows what it should (start)", max((yield from shown())) == 0)
    # a drag from the shelf, given up
    yield from L.drag_part("arm", rpos(P["arm"]))
    yield L.sleep(0.5)
    yield from E.key('ESC', *rpos(P["arm"]))
    L.send('LEFTMOUSE', 'RELEASE', *rpos(P["arm"]))
    yield L.sleep(1.5)
    d = yield from shown()
    L.check("after a cancelled shelf drag the bar shows the tool's keys", max(d) == 0, pixels=d, waiting=len(A.pending_new()))
    # mirror
    yield from drop_tile("arm", rpos(P["arm"]))
    L.check("mirror: one drop, two sides", len(A.pending_new()) == 2)
    p = A.current(); n = p["joint_names"][1]; q = A.part(p["twin"])
    a0, b0 = p["pos"][n].copy(), q["pos"][n].copy()
    k = handle(p["uid"], n)
    yield from drag(k, (k[0], k[1] - 30))
    da, db = A.part(p["uid"])["pos"][n] - a0, A.part(q["uid"])["pos"][n] - b0
    L.check("mirror: the other side follows the handle", da.length > 0.02 and abs(da.z - db.z) < 1e-3 and abs(da.x + db.x) < 1e-3, da=tuple(da), db=tuple(db))
    d = yield from shown()
    L.check("bar right after a drop", max(d) == 0, pixels=d)
    L.send('MOUSEMOVE', 'NOTHING', 700, 300)
    yield L.sleep(1.0)
    N.update(bar=0, view=0)
    yield L.sleep(5.0)
    L.check("idle for 5 s with waiting assets: no redraw loop", N["bar"] <= 1 and N["view"] <= 1, **N)
    # save and open with the tool on and the same words
    path = os.path.join(L.W, "tmp", "live_v.blend")
    with L.override():
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=False)
        bpy.ops.wm.open_mainfile(filepath=path)
    yield L.sleep(3.0)
    d = yield from shown()
    L.check("bar right after opening the same file", max(d) == 0, pixels=d, tool=T.tool_on(bpy.context), n=len(A.pending_new()))
    yield from E.key('RET', 700, 300)
    yield L.sleep(2.5)
    rig = bpy.context.edit_object
    L.check("mirror: Build makes both", len(A.asset_colls(rig)) == 2)
    A.select(A.parts()[0]["uid"])
    yield L.sleep(0.5)
    yield from E.key('X', 700, 300)
    yield L.sleep(1.5)
    L.check("mirror: Remove takes both", not A.asset_colls(bpy.context.edit_object))
    # a file without the tool, opened while the tool is on
    other = os.path.join(L.W, "blend", "body3d.blend")
    with L.override():
        bpy.ops.wm.open_mainfile(filepath=other)
    yield L.sleep(2.5)
    L.screenshot("other_file")
    L.check("another file in Object Mode: Blender's own status bar", SB.draw is not _hints, mode=bpy.context.mode, on=T.STATE["on"])
    # narrow, no guide
    yield from E.escape_splash()
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    bpy.context.scene.cursor.location = (body.matrix_world.translation.x, 0.0, 0.0)
    yield from L.frame_on([body], height_px=520, centre_px=(520, 400))
    P = body_points(body)
    with L.override():
        bpy.ops.bfa_rig.armature_assets_add()
    yield L.sleep(1.5)
    yield from L.frame_on([body], height_px=520, centre_px=(520, 420))
    yield from drop_tile("arm", rpos(P["arm"]))
    yield from drop_tile("leg", rpos(P["leg"]))
    with L.override():
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.33)
    yield L.sleep(1.0)
    w, _a = L.area3d()
    vs = sorted((a for a in w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width)
    a = vs[0]
    a.spaces.active.show_region_ui = True
    yield L.sleep(1.2)
    r = L.region(a, 'WINDOW'); th = L.region(a, 'TOOL_HEADER')
    L.log("narrow", a.width, "free", overlay.free_span(a, r, whole=False), "hint", bool(overlay.HINT.get(r.as_pointer())), "tool header", th and (th.x, th.y, th.width, th.height))
    L.check("no guide there", overlay.HINT.get(r.as_pointer()) is None)
    L.screenshot("narrow_no_guide")
    at = (int(r.x + overlay.free_span(a, r, whole=False)[0] + 10), int(r.y + r.height * 0.3))
    n0 = len(A.pending_new())
    yield from E.key('RET', *at)
    yield L.sleep(2.5)
    L.check("Enter builds in the narrow view", n0 == 2 and len(A.asset_colls(bpy.context.edit_object)) == 2, n0=n0)
    L.screenshot("narrow_built")


L.run(test, limit=170.0)
