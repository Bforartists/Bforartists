# SPDX-License-Identifier: GPL-2.0-or-later
"""Wrap-up, guide layout: Remove and Cancel keep their place whether Build and Cancel show or not, with sidebar and tool shelf open or closed at interface scales 1.0 and 1.25; where
the captions go the buttons are icons and each still has its tooltip. Leave's place in the guided steps is only logged.  run_live.ps1 -Script wrap_layout.py -Tag wl"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E, live_t_common as T
import bpy
from mathutils import Vector
from bfa_rigging import adjust as A, overlay
from live_pix import limb_point


def area():
    return L.area3d()[1]


def reg():
    return L.region(area(), 'WINDOW')


def h():
    return overlay.HINT.get(reg().as_pointer())


def hits():
    return {b: tuple(x[:4]) for b, x in zip(h()["buttons"], overlay.HIT[reg().as_pointer()])}


def over():
    w, a = L.area3d()
    return bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW'))


def shot_state(what):
    A._redraw()
    L.send('MOUSEMOVE', 'NOTHING', int(reg().x + reg().width / 2), int(reg().y + reg().height - 120))
    yield L.sleep(0.9)
    if h() is None:
        L.log("STATE", what, "| view", reg().width, "| no guide")
        return None
    st = dict(rect=tuple(h()["rect"]), labelled=h()["labelled"], hits=hits(), row=h()["row"])
    L.log("STATE", what, "| view", reg().width, "|", st["rect"], "labelled", st["labelled"], "|", {k: v[0] for k, v in st["hits"].items()}, "|", st["row"])
    return st


def tooltips(what):
    got = {}
    for i, (name, r) in enumerate(hits().items()):
        L.send('MOUSEMOVE', 'NOTHING', int(reg().x + (r[0] + r[2]) / 2), int(reg().y + (r[1] + r[3]) / 2))
        yield L.sleep(1.3)
        words = overlay.tooltip_of(dict(op=A_OPS[name.split()[0]], text=""))
        span, free = h()["tip_span"], h()["free"]
        inside = span is not None and free[0] <= span[0] and span[1] <= free[0] + free[1]          # not under the sidebar or tool shelf
        got[name] = (bool(h()["tooltip"]) and inside, words[:60])
        L.screenshot("%s_tip_%d" % (what, i))
    L.check("%s: every button shows a tooltip with words, clear of the side panels" % what, got and all(t and w for t, w in got.values()), got=got)


A_OPS = {"Build": "bfa_rig.adjust_apply", "Apply": "bfa_rig.adjust_apply", "Cancel": "bfa_rig.adjust_cancel", "Remove": "bfa_rig.asset_remove"}


def flip():
    with over():
        bpy.ops.bfa_rig.adjust_flip_bend()
    yield L.sleep(0.6)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices))
    body.location.x = 0.0
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets()
    yield L.sleep(1.0)
    yield from L.frame_on(ms, height_px=420, centre_px=(520, 430))
    Hh = body.dimensions.z
    bpy.context.edit_object.data.use_mirror_x = False
    yield from T.drop_tile("leg", T.rpos(limb_point(body, 0.06 * Hh, 0.30 * Hh)))
    first = yield from shot_state("one leg waiting")
    yield from E.key('RET', 800, 300)
    yield L.sleep(2.0)
    yield from T.back()
    A.select(A.parts()[0]["uid"])
    yield L.sleep(0.6)
    built = yield from shot_state("built, nothing waiting")
    L.check("after Build: only Remove is left", list(built["hits"]) == ["Remove"], got=list(built["hits"]))
    L.check("Remove stands where it stood with the leg waiting", built["hits"]["Remove"] == first["hits"]["Remove"], waiting=first["hits"]["Remove"], built=built["hits"]["Remove"])
    L.screenshot("built")
    yield from T.drop_tile("arm", T.rpos(limb_point(body, 0.27 * Hh, None)))
    more = yield from shot_state("an arm waiting beside the built leg")
    L.check("an asset waits again: Remove where it was", more["hits"]["Remove"] == built["hits"]["Remove"], a=more["hits"]["Remove"], b=built["hits"]["Remove"])
    with over():
        bpy.ops.bfa_rig.asset_remove()
    yield L.sleep(0.8)
    A.select(A.parts()[0]["uid"])
    sp = area().spaces.active
    for scale in (1.0, 1.25):
        bpy.context.preferences.view.ui_scale = scale
        yield L.sleep(1.2)
        for shelf, side in ((True, False), (True, True), (False, False), (False, True)):
            sp.show_region_toolbar, sp.show_region_ui = shelf, side
            yield L.sleep(0.8)
            name = "scale %.2f shelf %d sidebar %d" % (scale, shelf, side)
            tag = "s%d_%d%d" % (round(scale * 100), shelf, side)
            a = yield from shot_state(name + ", built")
            yield from flip()
            b = yield from shot_state(name + ", bend changed")
            L.screenshot(tag + "_changed")
            keep = b["hits"]["Remove"] == a["hits"]["Remove"] and b["rect"][:3] == a["rect"][:3] and a["labelled"] == b["labelled"]
            L.check("%s: Remove, the strip's ends and captions or icons the same with and without Apply and Cancel" % name, keep, built=a["hits"]["Remove"], changed=b["hits"]["Remove"], rects=(a["rect"], b["rect"]), labelled=b["labelled"], view=reg().width)
            if not b["labelled"]:
                yield from tooltips(tag)
            yield from flip()
        sp.show_region_toolbar, sp.show_region_ui = True, True
    # a narrow view at 1.25: a second view beside, so that the icons step is surely reached
    with over():
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.2)
    area().spaces.active.show_region_ui = True
    area().spaces.active.show_region_toolbar = True
    yield L.sleep(0.8)
    a = yield from shot_state("two views, built")
    yield from flip()
    yield from flip()
    b = yield from shot_state("two views, bend changed")
    if a is None or b is None:
        L.check("two narrow views: no guide in either state", a is None and b is None, view=reg().width)
    else:
        L.screenshot("two_views")
        L.check("two views: Remove keeps its place", a["hits"]["Remove"] == b["hits"]["Remove"], a=a["hits"]["Remove"], b=b["hits"]["Remove"], labelled=b["labelled"])
        L.check("two views: the captions are gone, the buttons are icons", not b["labelled"] and not a["labelled"], widths=[r[2] - r[0] for r in b["hits"].values()], view=reg().width)
        if not b["labelled"]:
            yield from tooltips("two")
    bpy.context.preferences.view.ui_scale = 1.0


L.run(test, limit=170.0)
