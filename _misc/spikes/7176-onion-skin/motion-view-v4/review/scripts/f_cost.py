"""F4: Spin Trails cost with every pose bone selected (hundreds of paths): full build, steady redraw, the per-redraw marks, a frame change with
Fade on, GPU memory of the trail batches; Off vs Axes vs Bounding Box, Whole Path and Around Edit. -- rigify|walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("f_cost %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
for pb in arm.pose.bones:
    pb.select = True
RT.targets_flag = True
win = make_win((0, 0, 1))
fill_all(4000); win.pump(0.5)
marks = dict(ms=0.0, n=0)
_real_marks = D.PathLayer._spin_marks


def marks_spy(self, *a, **k):
    t = time.perf_counter()
    try:
        return _real_marks(self, *a, **k)
    finally:
        marks["ms"] += (time.perf_counter() - t) * 1e3
        marks["n"] += 1


D.PathLayer._spin_marks = marks_spy
nverts = dict(v=0)
_real_bs = D.PathLayer._build_spin


def bs_spy(self, rt, sp_, pd, cfg, ob, focus, keys):
    d = P.build_spin(rt.cache, sp_, pd, cfg, ob, focus, keys)
    if d is not None:
        nl = 3 if cfg.spin_mode == 'AXES' else 8
        nverts["v"] += 2 * (len(d["frames"]) - 1) * nl
    return _real_bs(self, rt, sp_, pd, cfg, ob, focus, keys)


D.PathLayer._build_spin = bs_spy


def redraw_ms(n=10):
    t = time.perf_counter()
    for _ in range(n):
        win.redraw()
    return (time.perf_counter() - t) * 1e3 / n


base = None
for mode, rng, fade in (('OFF', 'WHOLE', False), ('AXES', 'WHOLE', False), ('BOX', 'WHOLE', False), ('AXES', 'EDIT', True), ('BOX', 'EDIT', True)):
    pg.spin_mode, pg.spin_range, pg.spin_fade = mode, rng, fade
    E.set_selection(RT, {})
    fill_all(); win.pump(0.2)
    RT.drawer.paths.items.clear(); nverts["v"] = 0
    D.STATS["spin_build_ms"] = 0.0
    t = time.perf_counter(); win.redraw(); full = (time.perf_counter() - t) * 1e3
    marks["ms"] = 0.0; marks["n"] = 0
    steady = redraw_ms(10)
    mk = marks["ms"] / 10.0
    f0 = sc.frame_current
    t = time.perf_counter()
    for i in range(5):
        sc.frame_set(f0 + i + 1); win.redraw()
    fc = (time.perf_counter() - t) * 1e3 / 5
    sc.frame_set(f0); win.redraw()
    mb = nverts["v"] * (12 + 16) / 1048576.0
    if base is None:
        base = (full, steady, fc)
    rows("%-5s %-5s Fade %-5s %d paths: first build+draw %.1f ms (spin build %.1f ms), steady redraw %.2f ms (Off %.2f; marks %.2f ms of it), frame change + redraw %.1f ms (Off %.1f), trail batches %.2f MB (%d verts)"
         % (mode, rng, fade, len(RT.specs), full, D.STATS.get("spin_build_ms", 0.0), steady, base[1], mk, fc, base[2], mb, nverts["v"]), True,
         dict(full=full, steady=steady, marks=mk, frame=fc, mb=mb))
# UI scale 2: line widths
pg.spin_mode = 'AXES'; pg.spin_range = 'WHOLE'
widths = []
_poly = D.PathLayer._poly
D.PathLayer._poly = lambda self, b, vp, w_: (widths.append(w_), _poly(self, b, vp, w_))[1]
for us in (1.0, 2.0):
    bpy.context.preferences.view.ui_scale = us
    widths.clear(); win.redraw()
    rows("UI scale %.1f (TH.scale() %.2f): line widths drawn %s" % (us, D.TH.scale(), sorted(set(round(x, 2) for x in widths))), True)
D.PathLayer._poly = _poly
bpy.context.preferences.view.ui_scale = 1.0
th = bpy.context.preferences.themes[0].user_interface
rows("theme axis colours read from user_interface.axis_x/y/z: %s (TH.axis_colors %s)" % ([tuple(round(c, 3) for c in getattr(th, n)) for n in ("axis_x", "axis_y", "axis_z")], [tuple(round(c, 3) for c in x) for x in D.TH.axis_colors()]), True)
rows.done("f_cost_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
