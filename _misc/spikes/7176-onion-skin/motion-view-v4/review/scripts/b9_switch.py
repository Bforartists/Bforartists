"""Bug 9 in a window stand-in (simwin): the launcher's walk / Rigify start, clicks on keys of the shown path through the gizmo, Edit Ghost
switched in a 'popover' (mouse out of the region) to On Selected Keys, clicks, back to While Editing, clicks. -- <walk|rigify> <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *

kind, tag = args()[0], args()[1]
rows = Rows("b9 Edit Ghost switch, window stand-in: %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
fill_all()
a = RT.cache.arms[arm.name]
ks = [f for f in (int(round(k)) for k in C.key_frames_of_bone(a, sp.bone)) if f in a.mats]
pos = np.array([a.mats[f][a.bidx[sp.bone]][:3, 3] for f in ks])
center = pos.mean(0)
span = float(np.ptp(pos, 0).max())
best = None
for side in ((1, 0, 0), (0, -1, 0), (0, 0, 1), (1, -1, 0.5)):
    for dist in (max(0.6, span * 1.4), max(1.2, span * 2.2)):
        view, proj = side_view(center, dist=dist, side=side)
        win = Window(view, proj)
        xy = project(win, pos)
        ok_k = [f for i, f in enumerate(ks) if 30 < xy[i][0] < W - 30 and 30 < xy[i][1] < H - 30 and
                min([np.linalg.norm(xy[i] - xy[j]) for j in range(len(ks)) if j != i] + [1e9]) > 14]
        if best is None or len(ok_k) > len(best[2]):
            best = (view, proj, ok_k, xy)
view, proj, ok_k, xy = best
win = Window(view, proj)
win.redraw()
print("keys", ks, "usable", ok_k, "spec", sp.label, flush=True)
K = {f: xy[ks.index(f)] for f in ok_k}


def sel():
    return sorted(RT.sel.get(sp.key, ()))


def try_click(f, label):
    r = win.click(K[f])
    rows("%s: click key %d -> route %s, selection %s" % (label, f, r, sel()), r == 'GIZMO' and sel() == [f], dict(hover=repr(RT.hover), edit=RT.edit))


win.enter(K[ok_k[0]] + np.array([200.0, 0]))
try_click(ok_k[1], "start (While Editing)")
try_click(ok_k[2], "start (While Editing)")
for variant in ("popover", "resting"):
    if variant == "popover":
        win.leave(); pg.edit_ghost = 'SELECTED'; win.pump(0.4); win.enter(K[ok_k[0]] + np.array([120.0, 40.0]))
    else:                                   # the mouse rests on a key while the property changes (sidebar, mouse came back at once)
        win.move(K[ok_k[3]], 3); win.pump(0.4); win.leave(); pg.edit_ghost = 'SELECTED'; win.pump(0.05); win.enter(K[ok_k[3]])
    win.pump(0.5)
    for f in (ok_k[3], ok_k[0], ok_k[1]):
        try_click(f, "%s, On Selected Keys" % variant)
    win.leave(); pg.edit_ghost = 'ACTIVE'; win.pump(0.4); win.enter(K[ok_k[0]] + np.array([120.0, -40.0])); win.pump(0.4)
    for f in (ok_k[2], ok_k[0], ok_k[3], ok_k[1]):
        try_click(f, "%s, back to While Editing" % variant)
# a quick sequence: several clicks fast, as an animator does
for f in ok_k[:4]:
    r = win.click(K[f], settle=0.05)
rows("fast clicks end with the last key selected %s" % sel(), sel() == [ok_k[3]])
rows("no gizmo failure", not RT.gizmo_failed)
rows("no draw error", not D.ERR["text"], D.ERR["text"])
print("PASSTHROUGH", win.passthrough, win.log[-6:])
rows.done("b9_switch_%s_%s" % (kind, tag))
RT.cache.finish(); pg.enabled = False; MV.unregister()
