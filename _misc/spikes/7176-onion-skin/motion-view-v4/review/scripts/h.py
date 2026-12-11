"""Shared helpers of the v3.1 review probes (on top of simwin): who is drawn as an onion skin, real-time pumping, mode / selection changes."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *

DRAWN = []
_real_draw_set = D.GhostLayer._draw_set


def _rec(self, rt, scene, cfg, name, a, fr, w):
    DRAWN.append((name, round(float(w), 3), sorted(int(x[0]) for x in fr)))
    return _real_draw_set(self, rt, scene, cfg, name, a, fr, w)


D.GhostLayer._draw_set = _rec


def make_win(center=(0, 0, 1)):
    v, p = side_view(center, dist=7.0, side=(0.6, -1, 0.4))
    return Window(v, p)


def drawn(win):
    """one forced redraw; -> {name: (weight, frames)} of the onion skin sets drawn"""
    DRAWN.clear()
    win.redraw()
    out = {}
    for n, w, fr in DRAWN:
        if w > 0.01:
            out[n] = (w, fr)
    return out


def names(win):
    return sorted(drawn(win))


def set_sel(objs, active, mode='OBJECT'):
    ctx = bpy.context
    if ctx.object is not None and ctx.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in ctx.view_layer.objects:
        o.select_set(o in objs)
    ctx.view_layer.objects.active = active
    if mode != 'OBJECT' and active is not None:
        bpy.ops.object.mode_set(mode=mode)
    RT.targets_flag = True


def settle(win, secs=0.6):
    win.pump(secs)


def until(win, cond, limit=5.0):
    """pump until cond() is true; -> seconds it took (None = never)"""
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < limit:
        win.pump(0.01)
        if cond():
            return time.perf_counter() - t0
    return None


def cache_state():
    c = RT.cache
    return dict(arms=sorted(c.arms), objs=sorted(c.objs), meshes=sorted(c.meshes),
                mesh_valid={n: sum(1 for v in m.valid.values() if v) for n, m in c.meshes.items()},
                mb=round(c.bytes() / 1048576.0, 3), tracked=sorted(o.name for o in c.tracked_objects()),
                want=sorted(c.want_mesh), filled=c.stats["frames_filled"], fill_s=round(c.stats["fill_time"], 3))
