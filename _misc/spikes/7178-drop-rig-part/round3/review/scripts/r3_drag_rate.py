# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live test R3 (torso stand): how often does a drag from the tile start? Repeated identical drags, two gesture styles:
'pause' (hover, wait 0.35 s, press, 6 px steps: the builder's style) and 'hand' (approach the tile in moves at 60 Hz, press at once,
move off in 5 px steps at 60 Hz). Every started drag is cancelled with Esc. -- <backend> <tag> [n]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy

N = int(L.ARGS[2]) if len(L.ARGS) > 2 else 12


def one(p0, T, style, drop):
    n0 = L.n_invokes()
    if style == "pause":
        yield from L.press_drag(p0, L.small_then(p0, T, 10))
    else:
        start = (500, 400)
        for q in L.line(start, p0, 8):
            L.send('MOUSEMOVE', 'NOTHING', *q); yield L.sleep(0.016)
        L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.03)
        for k in range(1, 11):
            L.send('MOUSEMOVE', 'NOTHING', p0[0] + 2 * k, p0[1] + 5 * k); yield L.sleep(0.016)
        for q in L.line((p0[0] + 20, p0[1] + 50), T, 10):
            L.send('MOUSEMOVE', 'NOTHING', *q); yield L.sleep(0.016)
        yield L.sleep(0.3)
    ok = L.n_invokes() > n0
    if ok:
        L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.15)
    L.send('LEFTMOUSE', 'RELEASE', *T); yield L.sleep(0.5)
    extra = L.n_invokes() - n0 - (1 if ok else 0)        # an invoke caused by the release (click mode) = the press was taken as a click
    if extra > 0 and drop._session_handles:
        L.send('ESC', 'PRESS', *T); yield L.sleep(0.05); L.send('ESC', 'RELEASE', *T); yield L.sleep(0.2)
    L.send('MOUSEMOVE', 'NOTHING', 600, 450); yield L.sleep(0.3)
    return ok, extra


def test():
    L.boot()
    drop = L.drop_mod()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    bpy.context.view_layer.objects.active = body
    wm.bfa_rig_kit = True
    yield L.sleep(3.0)              # give the shelf time to load before the first drag
    L.view('FRONT', [body], dist_scale=1.1)
    yield L.sleep(0.8)
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    T = L.to_px(sock["pos"]); p0 = L.tile()
    res = {"pause": [], "hand": []}
    for i in range(N):
        for style in ("pause", "hand"):
            g = one(p0, T, style, drop)
            r = None
            try:
                while True:
                    yield next(g)
            except StopIteration as e:
                r = e.value
            res[style].append(dict(i=i, started=r[0], click_invokes=r[1]))
            L.log("TRY", style, i, r)
            if not r[0] and sum(1 for x in res[style] if not x["started"]) <= 2:
                L.shot("fail_%s_%d" % (style, i))
    L.note("rates", {k: "%d of %d started" % (sum(1 for x in v if x["started"]), len(v)) for k, v in res.items()})
    L.note("tries", res)
    L.check("no bones built by the rate test", len(rig.data.bones) == 17, bones=len(rig.data.bones))


L.run(test)
