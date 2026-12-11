"""F3: how often the path items (and the spin batch) are rebuilt and the pick cache re-projected: idle redraws, hovering along a path dot by
dot, a key drag, two 3D views, frame changes (playback / scrubbing); Spin Off vs Axes (Fade on / off, Around Edit / Whole Path). -- walk|rigify <tag> [all]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
ALL = len(args()) > 2 and args()[2] == "all"
rows = Rows("f_rebuild %s [%s]%s" % (kind, tag, " all bones" if ALL else ""))
sc, arm, pg, sp = launch_like(kind)
if ALL:
    for pb in arm.pose.bones:
        pb.select = True
    RT.targets_flag = True
else:
    names_ = [b.name for b in arm.pose.bones]
    for pb in arm.pose.bones:
        pb.select = pb.name == sp.bone or pb.name in names_[1:5]
    RT.targets_flag = True
win = make_win((0, 0, 1))
win2 = Window(*side_view((0, 0, 1), dist=7.0, side=(-0.8, 0.5, 0.3)))
fill_all(2000); win.pump(0.5)
calls = dict(build_path=0, build_spin=0, spin_geometry=0)
_bp, _bs, _sg = P.build_path, P.build_spin, P.spin_geometry


def w(name, fn):
    def f(*a, **k):
        calls[name] += 1
        return fn(*a, **k)
    return f


P.build_path, P.build_spin, P.spin_geometry = w("build_path", _bp), w("build_spin", _bs), w("spin_geometry", _sg)


def snap():
    return dict(built=D.STATS["path_built"], spin=D.STATS.get("spin_batches", 0), pick=RT.pick_stats["builds"], **calls)


def delta(a, b):
    return {k: b[k] - a[k] for k in a}


def measure(label, fn):
    s0 = snap(); t0 = time.perf_counter()
    n = fn()
    dt = (time.perf_counter() - t0) * 1e3
    d = delta(s0, snap())
    rows("%-58s %s  %.1f ms total, %.2f ms per step (%d steps)" % (label, d, dt, dt / max(1, n), n), True, dict(d=d, ms=dt, n=n))
    return d


def idle():
    for _ in range(20):
        win.redraw()
    return 20


def hover_along():
    it = RT.drawer.paths.items[sp.key]
    pd = it["pd"]
    fr = [int(f) for f in pd.frames[pd.have]][3:23]
    n = 0
    for f in fr:
        xy = project(win, RT.drawer.paths.items[sp.key]["pd"].pos[list(pd.frames).index(f)][None])[0]
        win.move(tuple(xy), 1)
        win.redraw()
        n += 1
    win.leave(); win.pump(0.3)
    return n


def drag():
    it = RT.drawer.paths.items[sp.key]
    pd = it["pd"]
    k = int(pd.frames[pd.iskey][2])
    xy = project(win, pd.pos[list(pd.frames).index(k)][None])[0]
    win.move(tuple(xy), 2); win.pump(0.2)
    win.press()
    for i in range(10):
        win.move((xy[0] + 2 * (i + 1), xy[1] + 3 * (i + 1)), 1)
        win.redraw()
    win.release(); win.pump(0.3)
    bpy.ops.ed.undo_push(message="x") if False else None
    win.leave(); win.pump(0.3)
    return 10


def two_views():
    for _ in range(10):
        win.redraw(); win2.redraw()
    return 20


def frames():
    f0 = sc.frame_current
    for i in range(20):
        sc.frame_set(f0 + 1 + i)
        win.pump(0.02)
        win.redraw()
    sc.frame_set(f0); win.pump(0.2)
    return 20


for mode, rng, fade in (('OFF', 'EDIT', True), ('AXES', 'EDIT', True), ('AXES', 'EDIT', False), ('AXES', 'WHOLE', True), ('AXES', 'WHOLE', False)):
    pg.spin_mode, pg.spin_range, pg.spin_fade = mode, rng, fade
    E.set_selection(RT, {})
    fill_all(); win.pump(0.3); win.redraw()
    rows("== Spin %s, %s, Fade %s: %d paths" % (mode, rng, fade, len(RT.specs)), True)
    measure("  idle: 20 redraws", idle)
    measure("  hover along the path, 20 dots (move + redraw)", hover_along)
    measure("  drag a key 10 steps (move + redraw)", drag)
    fill_all(); win.pump(0.3)
    measure("  two 3D views, 10 redraws each", two_views)
    measure("  20 frame changes (playback / scrub), one redraw each", frames)
rows.done("f_rebuild_%s_%s%s" % (kind, tag, "_all" if ALL else ""))
P.build_path, P.build_spin, P.spin_geometry = _bp, _bs, _sg
pg.enabled = False
MV.unregister()
