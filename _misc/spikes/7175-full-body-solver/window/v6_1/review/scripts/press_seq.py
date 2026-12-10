"""REVIEW v6.1, check A (event sequences a window sends): -- <out> <kind>
on skin far from a dot, on a dot, on empty space: hover then PRESS (plain / Ctrl / Alt) -> moves -> RELEASE; a click then a second press within the double-click time
(Blender sends it as DOUBLE_CLICK; if nothing handles it, again as PRESS)."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, evr
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
Pw_ = bpy.context.window_manager.puppet_w5; Pw_.surface_drag = True
cam = evr.Cam(R, R.map["meshes"]); region, rv3d = evr.install(PW, cam); ctx = evr.Ctx(G["arm"], region, rv3d); OPS = evr.opclasses(PW)
P = C.joint_positions(); scr = np.array([cam.to2(p) for p in P])
# a skin point far from every dot (on the chest / a limb), a dot, empty space
pts = []
for x in range(0, cam.W, 7):
    for y in range(0, cam.H, 7):
        o, v = cam.ray(x, y); h = C.skin_ray(np.array(o), np.array(v))
        if h is not None and h["joint"] is not None and np.min(np.linalg.norm(scr - [x, y], axis=1)) > 40: pts.append((x, y, S.names[h["joint"]]))
skin = [pts[len(pts) // 3], pts[len(pts) // 2], pts[2 * len(pts) // 3]]
dot = tuple(scr[S.N // 2]); empty = (5.0, 5.0)
res = dict(kind=KIND, rows=[])
def seq(label, x, y, mods=(), dbl=False, ak=False):
    rv.autokey(ak); snap = C.snap_all(); before = C.joint_positions().copy(); pins0 = sorted(C.pins); cons0 = len(C.contacts.read())
    evr.handle(PW, ctx, evr.ev('MOUSEMOVE', 'NOTHING', x, y), OPS)
    kw = dict(ctrl='ctrl' in mods, alt='alt' in mods)
    if dbl:   # first click: press + release without a move, then the second press as DOUBLE_CLICK
        t = evr.handle(PW, ctx, evr.ev('LEFTMOUSE', 'PRESS', x, y, **kw), OPS)
        if t and t[-1][1] == ['RUNNING_MODAL']: t[-1][2].modal(ctx, evr.ev('LEFTMOUSE', 'RELEASE', x, y))
        t = evr.handle(PW, ctx, evr.ev('LEFTMOUSE', 'DOUBLE_CLICK', x, y, **kw), OPS)
    else: t = evr.handle(PW, ctx, evr.ev('LEFTMOUSE', 'PRESS', x, y, **kw), OPS)
    tried = [(a, b) for a, b, _ in t]; surf = None
    if t and t[-1][0] == "puppet.drag" and t[-1][1] == ['RUNNING_MODAL']:
        op = t[-1][2]; surf = bool(op.surface)
        for s in range(1, 9): op.modal(ctx, evr.ev('MOUSEMOVE', 'NOTHING', x + 6 * s, y + 4 * s, **kw))
        n = 0
        while op.d.pending and n < 200: op.d.settle(); n += 1
        op.modal(ctx, evr.ev('LEFTMOUSE', 'RELEASE', x + 48, y + 32))
    moved = float(np.linalg.norm(C.joint_positions() - before, axis=1).max() * 1e3)
    row = dict(label=label, mods=list(mods), dbl=dbl, autokey=ak, tried=tried, surface=surf, moved_mm=round(moved, 1), pins_before=pins0, pins_after=sorted(C.pins), contacts_added=len(C.contacts.read()) - cons0, msg=C.msg)
    res["rows"].append(row); rv.log("SEQ", json.dumps(row, default=str))
    C.restore_all(snap); C.drag = None; C.pins = {}; C.save_pins(); C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.hover = None; C.hover_sec = None
for i, (x, y, jn) in enumerate(skin):
    for mods in ((), ("ctrl",), ("alt",)): seq("skin%d %s" % (i, jn.split(":")[-1]), x, y, mods)
    seq("skin%d dbl" % i, x, y, dbl=True); seq("skin%d dbl autokey" % i, x, y, dbl=True, ak=True)
for mods in ((), ("ctrl",), ("alt",)): seq("dot", dot[0], dot[1], mods)
seq("empty", *empty); seq("empty dbl", *empty, dbl=True)
rv.dumpj("press_seq_%s.json" % KIND, res)
