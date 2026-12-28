# SPDX-License-Identifier: GPL-2.0-or-later
"""Gestures of the #7405 live tests."""
import live_lib as L
import live_e as E
import bpy
from bfa_rigging import drop, adjust as A, overlay


def rpos(p):
    q = L.view_to_window(p)
    return (int(q[0]), int(q[1]))


def region_origin():
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    return (r.x, r.y)


def handle(uid, name):
    return rpos(A.part(uid)["pos"][name])          # may lie under the hint strip: a handle stays draggable there


def hint_now():
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    return overlay.HINT.get(r.as_pointer())


def button_at(text):
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    h = overlay.HINT[r.as_pointer()]
    hits = [x for x in overlay.HIT[r.as_pointer()] if x[4]]
    i = h["buttons"].index(text)
    x0, y0, x1, y1 = hits[i][:4]
    return (int(r.x + (x0 + x1) / 2), int(r.y + (y0 + y1) / 2))


def drag(p0, p1, steps=8, **mods):
    L.send('MOUSEMOVE', 'NOTHING', *p0, **mods)
    yield L.sleep(0.25)
    L.send('LEFTMOUSE', 'PRESS', *p0, **mods)
    yield L.sleep(0.15)
    for k in range(1, steps + 1):
        L.send('MOUSEMOVE', 'NOTHING', *[int(v) for v in L.lerp(p0, p1, k / steps)], **mods)
        yield L.sleep(0.05)
    yield L.sleep(0.3)
    L.screenshot("dragging") if mods.get("shot") else None
    L.send('LEFTMOUSE', 'RELEASE', *p1, **mods)
    yield L.sleep(0.6)


def back():
    """BFA #7405: after a Build the Tweak tool is active (Edit Mode); the set goes on with Build Rig from Assets"""
    from bfa_rigging import tool
    ob = bpy.context.view_layer.objects.active
    if ob is not None and ob.type == 'ARMATURE' and ob.mode == 'EDIT' and not tool.build_on(bpy.context):
        with L.override():
            bpy.ops.wm.tool_set_by_id(name=tool.TOOL_ID)
        yield L.sleep(1.0)


def drop_tile(part, at):
    n0 = len(A.pending_new())
    yield from L.drag_part(part, at)
    L.screenshot("drag_%s" % part)
    L.send('LEFTMOUSE', 'RELEASE', *at)
    yield L.until(lambda: not drop._session_handles, 25.0)
    yield L.sleep(1.0)
    L.CUR[0] = tuple(at)


def dbl(at):
    for _n in range(2):
        L.send('MOUSEMOVE', 'NOTHING', *at)
        yield L.sleep(0.05)
        L.send('LEFTMOUSE', 'PRESS', *at)
        yield L.sleep(0.05)
        L.send('LEFTMOUSE', 'RELEASE', *at)
        yield L.sleep(0.05)
    yield L.sleep(0.6)
