# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R4 (torso stand): which preceding action makes the next drag from the tile fail?
-- <backend> <tag> <first: click|drag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy

FIRST = L.ARGS[2] if len(L.ARGS) > 2 else "drag"


def sel():
    return sorted(o.name for o in bpy.context.selected_objects)


def deselect():
    for o in bpy.context.view_layer.objects:
        o.select_set(False)


def test():
    L.boot()
    drop = L.drop_mod()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    deselect()
    bpy.context.view_layer.objects.active = body
    wm.bfa_rig_kit = True
    yield L.sleep(2.0)
    L.view('FRONT', [body], dist_scale=1.1)
    yield L.sleep(0.8)
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    T = L.to_px(sock["pos"]); p0 = L.tile()
    nav = (L.region(L.area3d(), 'WINDOW').x + 810, L.region(L.area3d(), 'WINDOW').y + 600)
    side = (L.region(L.area3d(), 'UI').x + 100, L.region(L.area3d(), 'UI').y + 300)
    empty = (250, 500)
    log = []

    def attempt(label, release_at=None, esc=True):
        """one drag from the tile to T; returns started"""
        deselect()
        n0 = L.n_invokes()
        yield from L.press_drag(p0, L.small_then(p0, T, 10))
        ok = L.n_invokes() > n0
        q = release_at or T
        if ok and release_at is not None:
            for k in L.line(T, q, 5):
                L.send('MOUSEMOVE', 'NOTHING', *k); yield L.sleep(0.03)
            yield L.sleep(0.3)
        if ok and esc and release_at is None:
            L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.15)
        L.send('LEFTMOUSE', 'RELEASE', *q); yield L.sleep(0.7)
        log.append(dict(label=label, started=ok, selected_after=sel(), bones=len(bpy.data.objects["Arm"].data.bones)))
        L.log("ATTEMPT", log[-1])
        if not ok and len([x for x in log if not x["started"]]) <= 3:
            L.shot("fail_%s" % label)
        L.send('MOUSEMOVE', 'NOTHING', 600, 450); yield L.sleep(0.3)
        return ok

    if FIRST == "click":
        L.send('MOUSEMOVE', 'NOTHING', *empty); yield L.sleep(0.3)
        L.send('LEFTMOUSE', 'PRESS', *empty); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', *empty); yield L.sleep(0.5)
        log.append(dict(label="click_in_empty_viewport_first"))
    yield from attempt("first_drag")
    yield from attempt("after_first")
    yield from attempt("after_esc")
    yield from attempt("release_over_nav_gizmo", release_at=nav)
    yield from attempt("after_release_over_nav_gizmo")
    yield from attempt("again_1")
    yield from attempt("release_over_sidebar", release_at=side)
    yield from attempt("after_release_over_sidebar")
    yield from attempt("release_on_socket_builds", release_at=T, esc=False)
    yield from attempt("after_a_build")
    L.send('MOUSEMOVE', 'NOTHING', *empty); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *empty); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', *empty); yield L.sleep(0.5)
    yield from attempt("after_click_in_viewport")
    yield from attempt("again_2")
    L.note("attempts", log)
    L.note("rate", "%d of %d started" % (sum(1 for x in log if x.get("started")), sum(1 for x in log if "started" in x)))


L.run(test)
