# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the guide (points 5, 11, 12, 16): one place at the bottom middle whatever the mouse does, sidebar and tool shelf open or closed, in two 3D Views; the part above
it fades in and out and nothing redraws afterwards; its buttons are clicked. run_live.ps1 -Script live_guide.py -Tag guide -Blend blend/body3d.blend"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import adjust as A, tool, overlay
import live_t_common as T
from live_pix import limb_point


def views():
    return [a for a in L.win().screen.areas if a.type == 'VIEW_3D']


def wreg(a):
    return L.region(a, 'WINDOW')


def hint_of(a):
    return overlay.HINT.get(wreg(a).as_pointer())


def move(x, y):
    L.send('MOUSEMOVE', 'NOTHING', x, y)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on(ms, height_px=470, centre_px=(520, 420))
    H = body.dimensions.z
    yield from T.drop_tile("leg", T.rpos(limb_point(body, 0.06 * H, 0.30 * H)))
    a = views()[0]
    r = wreg(a)
    rects, open_tops = set(), []
    spots = [(r.x + 30, r.y + r.height - 60), (r.x + r.width / 2, r.y + r.height / 2), (r.x + r.width / 2, r.y + 30), (r.x + r.width - 40, r.y + 200),
             (r.x + 60, r.y + 60), (10, 10), (r.x + r.width + 100, r.y + 300), (r.x + r.width / 2, r.y + r.height + 30), (r.x + r.width / 2 + 100, r.y + 60)]
    for _round in range(2):
        for x, y in spots:
            move(x, y)
            for _n in range(3):
                yield L.sleep(0.07)
                h = hint_of(a)
                if h:
                    rects.add(tuple(h["rect"]))
    L.check("the guide stands in one place over %d mouse positions" % len(spots), len(rects) == 1, rects=list(rects))
    rect = next(iter(rects))
    free = hint_of(a)["free"]          # BFA #7405: a row too wide to be centred beside an open sidebar stands against it
    L.check("it is at the bottom middle of the view, or against the sidebar where centred it would lie under it", (abs((rect[0] + rect[2]) / 2 - r.width / 2) < 2
            or (r.width / 2 + (rect[2] - rect[0]) / 2 > free[0] + free[1] - 12 and free[0] + free[1] - rect[2] < 12)) and rect[1] < 120, rect=rect, width=r.width, free=free)
    # fade
    move(r.x + r.width / 2, r.y + r.height - 100)
    yield L.sleep(0.8)
    L.check("away from the guide the part above is closed", hint_of(a)["alpha"] == 0.0, alpha=hint_of(a)["alpha"])
    move(r.x + rect[0] + 60, r.y + rect[1] + 14)          # on the words, not on the mark
    seen, t0 = [], time.monotonic()
    while time.monotonic() - t0 < 0.8:
        yield L.sleep(0.01)
        seen.append((round(time.monotonic() - t0, 3), round(hint_of(a)["alpha"], 2)))
    steps = sorted({v for _t, v in seen})
    full = next((t for t, v in seen if v >= 1.0), None)
    L.check("it fades in through steps, within 0.4 s", full is not None and 0.1 <= full < 0.4 and len([v for v in steps if 0.0 < v < 1.0]) >= 2, full_at=full, steps=steps)
    L.check("no timer runs once it is open", not bpy.app.timers.is_registered(overlay._fade_tick))
    L.check("open, the guide has not moved", tuple(hint_of(a)["rect"]) == rect)
    move(r.x + r.width / 2, r.y + r.height - 100)
    seen, t0 = [], time.monotonic()
    while time.monotonic() - t0 < 0.8:
        yield L.sleep(0.01)
        seen.append(round(hint_of(a)["alpha"], 2))
    L.check("it fades out through steps", seen[-1] == 0.0 and len({v for v in seen if 0.0 < v < 1.0}) >= 2, steps=sorted(set(seen)))
    L.check("no timer runs once it is closed", not bpy.app.timers.is_registered(overlay._fade_tick))
    count = [0]

    def tally():
        count[0] += 1
    handle = bpy.types.SpaceView3D.draw_handler_add(tally, (), 'WINDOW', 'POST_PIXEL')
    yield L.sleep(0.3)
    count[0] = 0
    yield L.sleep(2.0)
    bpy.types.SpaceView3D.draw_handler_remove(handle, 'WINDOW')
    L.check("at rest the view is not redrawn", count[0] <= 1, redraws_in_2_s=count[0])
    # sidebar and tool shelf
    sp = a.spaces.active
    for ui_, tools in ((False, False), (True, False), (False, True), (True, True)):
        sp.show_region_ui, sp.show_region_toolbar = ui_, tools
        yield L.sleep(0.8)
        h, rr = hint_of(a), wreg(a)
        x0, x1 = h["rect"][0], h["rect"][2]
        left, free = h["free"]
        L.check("sidebar %s, tool shelf %s: inside the free part, at the middle unless a region lies over it" % (ui_, tools),
                x0 >= left and x1 <= left + free and (abs((x0 + x1) / 2 - rr.width / 2) < 2 or x0 - left < 12 or left + free - x1 < 12), rect=h["rect"], free=h["free"], width=rr.width)
    L.screenshot("one_view")
    # two views
    with L.override():
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.5)
    both = views()
    for v in both:
        v.spaces.active.show_region_ui = False
    yield L.sleep(1.0)
    hs = [(hint_of(v), wreg(v)) for v in both]
    shown = [(h, rr) for h, rr in hs if h]
    L.check("two views: each wide enough one has it at its bottom middle", len(both) == 2 and all((abs((h["rect"][0] + h["rect"][2]) / 2 - rr.width / 2) < 2 or h["rect"][0] - h["free"][0] < 12) and h["rect"][1] == shown[0][0]["rect"][1] for h, rr in shown),
            views=len(both), shown=len(shown), rects=[h["rect"] for h, _r in shown], widths=[rr.width for _h, rr in hs])
    L.screenshot("two_views")
    with L.override():
        bpy.ops.screen.area_join(source_xy=(both[1].x + 5, both[1].y + 5), target_xy=(both[0].x + 5, both[0].y + 5))
    yield L.sleep(1.5)
    # a click on a button of the guide
    a = views()[0]
    a.spaces.active.show_region_ui = True
    yield L.sleep(1.0)
    r = wreg(a)
    hit = next(x for x in overlay.HIT[r.as_pointer()] if x[4] == "bfa_rig.adjust_apply")
    at = (r.x + (hit[0] + hit[2]) / 2, r.y + (hit[1] + hit[3]) / 2)
    move(*at); yield L.sleep(0.3)
    L.screenshot("button_hover")
    L.send('LEFTMOUSE', 'PRESS', *at); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', *at); yield L.sleep(3.0)
    from bfa_rigging import tool          # BFA #7405: Build stays in Edit Mode and picks Tweak
    L.check("the Build button of the guide builds, stays in Edit Mode and picks Tweak", bpy.context.mode == 'EDIT_ARMATURE' and tool._tool_idname(bpy.context.window_manager.windows[0].workspace) == tool.TWEAK and len(bpy.context.edit_object.data.edit_bones) > 5, mode=bpy.context.mode)
    L.screenshot("built")
    with L.override():
        bpy.ops.ed.undo()
    yield L.sleep(2.0)
    L.check("Ctrl+Z: Edit Mode with the asset waiting again", bpy.context.mode == 'EDIT_ARMATURE' and [p["label"] for p in A.pending_new()] == ["Leg.L"], mode=bpy.context.mode, waiting=[p["label"] for p in A.pending_new()])


L.run(test)
