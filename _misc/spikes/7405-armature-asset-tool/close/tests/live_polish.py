# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405, polish, by pixels and by mouse: the guide is as slim as the header (scale 1.0 and 1.25); its buttons light up, go down, explain themselves and act on release;
a drop and a drag on its background reach the view; the wizard's mark answers to nothing; with the view's gizmos off, and while the move arrows are dragged, the handles stay.
run_live.ps1 -Script live_polish.py -Tag polish -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import live_t_common as T
import bpy
import numpy as np
from mathutils import Vector
from bfa_rigging import adjust as A, tool, overlay, hint
from live_pix import grab, limb_point


def area():
    return L.area3d()[1]


def reg():
    return L.region(area(), 'WINDOW')


def h():
    return overlay.HINT.get(reg().as_pointer())


def win_rect(b):
    r = reg()
    return int(r.x + b[0]), int(r.y + b[1]), int(r.x + b[2]), int(r.y + b[3])


def at(x, y):
    r = reg()
    return int(r.x + x), int(r.y + y)


def crop(img, b, pad=0):
    x0, y0, x1, y1 = win_rect(b)
    return img[y0 - pad:y1 + pad, x0 - pad:x1 + pad].copy()


def share(a, b):
    return float((np.abs(a - b).max(axis=2) > 0.02).mean())


def move(p, t=0.7):
    L.send('MOUSEMOVE', 'NOTHING', *p)
    yield L.sleep(t)


def knee():
    p = A.current()
    return bpy.context.edit_object.matrix_world @ p["pos"][p["joint_names"][1]]


def bring(point, px):
    """pans the view so that the world point stands at the region pixel px"""
    from bpy_extras import view3d_utils
    r, rv = reg(), area().spaces.active.region_3d
    q = view3d_utils.location_3d_to_region_2d(r, rv, point)
    a = view3d_utils.region_2d_to_location_3d(r, rv, q, point)
    b = view3d_utils.region_2d_to_location_3d(r, rv, px, point)
    rv.view_location += a - b
    r.tag_redraw()


def measured():
    """(height, width) of the guide in pixels: what changes on the screen when there is no guide"""
    A._redraw()
    yield L.sleep(0.8)
    with_ = grab()
    real = hint.content
    hint.content = lambda context: None
    A._redraw()
    yield L.sleep(0.8)
    without = grab()
    hint.content = real
    A._redraw()
    yield L.sleep(0.6)
    r = reg()
    d = np.abs(with_ - without).max(axis=2)[r.y:r.y + r.height // 2, r.x:r.x + r.width] > 0.012
    ys, xs = np.nonzero(d)
    return (0, 0) if not len(ys) else (int(ys.max() - ys.min()) + 1, int(xs.max() - xs.min()) + 1)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from L.frame_on(ms, height_px=420, centre_px=(520, 470))
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on(ms, height_px=420, centre_px=(520, 470))
    H = body.dimensions.z
    bpy.context.edit_object.data.use_mirror_x = False
    yield from T.drop_tile("leg", T.rpos(limb_point(body, 0.06 * H, 0.30 * H)))
    L.check("a leg waits", len(A.parts()) == 1)
    # ---- size
    for scale in (1.0, 1.25):
        bpy.context.preferences.view.ui_scale = scale
        yield L.sleep(1.5)
        yield from move(at(reg().width / 2, reg().height - 120))
        header = L.region(area(), 'HEADER').height
        height, width = yield from measured()
        L.check("scale %s: the guide is at most 1.3 times as high as the header" % scale, 0 < height <= 1.3 * header + 1, guide=height, header=header, width=width,
                view=reg().width, half=reg().width // 2, row=h()["row"], second=h()["second"])
        L.screenshot("guide_%s" % str(scale).replace(".", ""))
    bpy.context.preferences.view.ui_scale = 1.0
    yield L.sleep(1.5)
    # ---- buttons
    away = at(reg().width / 2, reg().height - 120)
    yield from move(away)
    i = h()["buttons"].index("Remove")
    rect = overlay.HIT[reg().as_pointer()][i][:4]
    label = at(rect[2] - 12, (rect[1] + rect[3]) / 2)          # on the caption, away from the icon
    base = crop(grab(), rect)
    yield from move(label, 0.25)
    over = crop(grab(), rect)
    L.check("the whole button lights up under the mouse, on its caption too", share(base, over) > 0.6, share=share(base, over))
    yield L.sleep(0.8)
    L.check("a tooltip after a rest", h()["tooltip"])
    L.screenshot("button_tooltip")
    L.send('LEFTMOUSE', 'PRESS', *label)
    yield L.sleep(0.5)
    down = crop(grab(), rect)
    L.check("held down it looks pressed", share(over, down) > 0.5, share=share(over, down))
    L.screenshot("button_pressed")
    L.check("nothing happens while it is held", len(A.parts()) == 1)
    yield from move(away, 0.4)
    L.send('LEFTMOUSE', 'RELEASE', *away)
    yield L.sleep(0.6)
    L.check("let go beside it: nothing happens", len(A.parts()) == 1 and not overlay.PRESS, parts=len(A.parts()))
    L.check("away from it: the button as before, no tooltip", share(base, crop(grab(), rect)) < 0.02 and not h()["tooltip"])
    yield from E.click(label, settle=1.0)
    L.check("a click on the caption runs it: Remove", len(A.parts()) == 0, parts=len(A.parts()))
    with L.override():
        bpy.ops.bfa_rig.adjust_undo()
    yield L.sleep(1.0)
    L.check("undo brings the leg back", len(A.parts()) == 1)
    j = h()["buttons"].index("Remove")
    rect = overlay.HIT[reg().as_pointer()][j][:4]
    yield from E.click(at(rect[0] + 14, (rect[1] + rect[3]) / 2), settle=1.0)
    L.check("a click on the icon runs it too", len(A.parts()) == 0, parts=len(A.parts()))
    # ---- a drop released on the guide's background
    yield from move(away)
    x0, y0, x1, y1 = h()["rect"]
    spot = (x0 + 90, (y0 + y1) / 2)
    bring(Vector((0.06 * H, 0, 0.30 * H)), spot)
    yield L.sleep(0.8)
    x0, y0, x1, y1 = h()["rect"]
    spot = (x0 + 90, (y0 + y1) / 2)
    bring(Vector((0.06 * H, 0, 0.30 * H)), spot)
    yield L.sleep(0.8)
    yield from T.drop_tile("leg", at(*spot))
    L.check("an asset dropped on the guide lands on the model behind it", len(A.parts()) == 1, parts=[p["label"] for p in A.parts()], spot=spot, rect=h()["rect"])
    if not A.parts():
        return

    def under(where):
        """the knee brought under a place of the guide, then dragged upwards from there -> (how far it moved, where it stood)"""
        for _n in range(2):
            x0, y0, x1, y1 = h()["rect"]
            bring(knee(), where(x0, y0, x1, y1))
            yield L.sleep(0.8)
        x0, y0, x1, y1 = h()["rect"]
        px = where(x0, y0, x1, y1)
        before = knee().copy()
        p0 = at(*px)
        yield from T.drag(p0, (p0[0] + 10, p0[1] + 90))
        moved = (knee() - before).length
        if moved > 1e-5:
            with L.override():
                bpy.ops.bfa_rig.adjust_undo()
            yield L.sleep(0.8)
        return moved, px
    moved, px = yield from under(lambda x0, y0, x1, y1: (x0 + 90, (y0 + y1) / 2))
    L.check("a handle behind the guide's words is dragged", moved > 0.02, moved=moved, at=px)
    moved, px = yield from under(lambda x0, y0, x1, y1: (x0 + 16, (y0 + y1) / 2))
    L.check("a handle behind the wizard's mark is dragged: the mark takes no click", moved > 0.02, moved=moved, at=px)

    def button_spot(x0, y0, x1, y1):
        b = overlay.HIT[reg().as_pointer()][h()["buttons"].index("Remove")][:4]
        return (b[2] - 12, (b[1] + b[3]) / 2)
    moved, px = yield from under(button_spot)
    L.check("a handle behind a button is the button's", moved < 1e-5 and len(A.parts()) == 1, moved=moved)
    yield from L.frame_on(ms, height_px=420, centre_px=(520, 470))
    # ---- the mark answers to nothing
    yield from move(away, 1.0)
    x0, y0, x1, y1 = h()["rect"]
    still = crop(grab(), (x0, y0, x1, y1), 60)
    yield from move(at(x0 + 16, (y0 + y1) / 2), 1.2)
    now = crop(grab(), (x0, y0, x1, y1), 60)
    L.check("pointing at the wizard's mark changes nothing: no light, no tooltip, nothing opens", share(still, now) < 0.001 and h()["alpha"] == 0.0 and not h()["tooltip"],
            share=share(still, now), alpha=h()["alpha"])
    yield from move(at(x0 + 90, (y0 + y1) / 2), 1.0)
    L.check("pointing at the words opens the keys", h()["alpha"] == 1.0, alpha=h()["alpha"])
    L.screenshot("keys_open")
    # ---- without the view's gizmos
    space = area().spaces.active

    def yellow():
        from bpy_extras import view3d_utils
        q = view3d_utils.location_3d_to_region_2d(reg(), space.region_3d, knee())
        c = crop(grab(), (q.x - 9, q.y - 9, q.x + 9, q.y + 9))
        return int(((c[..., 0] > 0.6) & (c[..., 1] > 0.35) & (c[..., 2] < 0.45)).sum())
    yield from move(away)
    with_ = yellow()
    space.show_gizmo = False
    A._redraw()
    yield L.sleep(1.0)
    L.check("view gizmos off: handles drawn, the guide says its words, no buttons to hit", yellow() > 0.5 * with_ and h() is not None and not overlay.HIT.get(reg().as_pointer()) == None,
            yellow=yellow(), with_gizmos=with_)
    L.screenshot("gizmos_off")
    space.show_gizmo = True
    A._redraw()
    yield L.sleep(1.0)
    # ---- the move arrows are another gizmo: the handles stay while one is dragged
    p = A.current()
    wm = bpy.context.window_manager
    wm.bfa_rig_adj_gizmo = True
    A.ADJ["selected"] = {(p["uid"], p["joint_names"][1])}
    A._redraw()
    yield L.sleep(1.0)
    from bpy_extras import view3d_utils
    q = view3d_utils.location_3d_to_region_2d(reg(), space.region_3d, knee())
    before = knee().copy()
    p0 = at(q.x, q.y + 55)          # on the upward arrow
    yield from move(p0, 0.4)
    L.send('LEFTMOUSE', 'PRESS', *p0)
    yield L.sleep(0.2)
    for k in range(1, 7):
        L.send('MOUSEMOVE', 'NOTHING', p0[0], p0[1] + 8 * k)
        yield L.sleep(0.06)
    yield L.sleep(0.5)
    mid = yellow()
    L.screenshot("arrow_dragged")
    L.send('LEFTMOUSE', 'RELEASE', p0[0], p0[1] + 48)
    yield L.sleep(0.8)
    L.check("while a move arrow is dragged the handles are drawn", (knee() - before).length > 0.02 and mid > 0.5 * with_, moved=(knee() - before).length, yellow=mid)
    wm.bfa_rig_adj_gizmo = False


L.run(test, limit=175)
