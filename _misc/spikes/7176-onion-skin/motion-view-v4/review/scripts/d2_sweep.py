"""D: the faster hover. Sweep the mouse along a path's frame dots at 5 / 20 / 60 dots per second with the real timer (simwin): edit ghosts at full
strength per redraw (single-ghost invariant), prefetch fills (frames, ms, MB), what is wanted after leaving, prefetch during playback / a drag;
and how long a previous edit ghost stands in for a frame whose mesh never fills. -- walk|rigify <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("d2_sweep %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
win = make_win((0, 0, 1) if kind == "walk" else (0, 0, 1.2))
fill_all(); settle(win, 0.6)
win.redraw()
pd = RT.drawer.paths.items[sp.key]["pd"]
idx = [i for i in range(len(pd.frames)) if pd.have[i]]
xy = project(win, pd.pos[idx])
pts = [(float(x), float(y)) for x, y in xy]
rows("path %s: %d dots on screen" % (sp.key[1:], len(pts)), len(pts) > 10)

real_items = RT.eg.items
peak = {"full": 0, "total": 0}


def items_rec(*a, **k):
    its = real_items(*a, **k)
    full = sum(1 for x in its if x[2] > 0.99)
    tot = sum(1 for x in its if x[2] > 0.01)
    peak["full"] = max(peak["full"], full)
    peak["total"] = max(peak["total"], tot)
    return its


RT.eg.items = items_rec
for rate in (5, 20, 60):
    peak.update(full=0, total=0)
    st0 = dict(RT.cache.stats); mb0 = RT.cache.bytes() / 1048576.0
    t0 = time.perf_counter()
    n = min(len(pts), max(8, int(rate * 1.5)))
    shown = 0
    for p in pts[:n]:
        win.move(p, 1)
        win.pump(max(0.0, 1.0 / rate - 0.012))
        shown += any(x[2] > 0.99 for x in real_items())
    dt = time.perf_counter() - t0
    st1 = dict(RT.cache.stats); mb1 = RT.cache.bytes() / 1048576.0
    rows("%2d dots/s, %d dots in %.2f s: peak edit ghosts full %d, drawn %d; a full ghost after %d of %d dots; cache filled %d frames in %.0f ms, %.2f -> %.2f MB"
         % (rate, n, dt, peak["full"], peak["total"], shown, n, st1["frames_filled"] - st0["frames_filled"], (st1["fill_time"] - st0["fill_time"]) * 1e3, mb0, mb1),
         peak["full"] <= 1 and peak["total"] <= 2)
win.leave(); win.pump(0.5)
rows("after leaving: prefetch centre %s, mesh frames still wanted %d, pending %d" % (RT.prefetch_center, len(RT.cache.want_mesh), len(RT.cache.pending())), RT.prefetch_center is None)
# prefetch during playback / a drag
win.enter(pts[len(pts) // 2]); win.pump(0.2)
c_hover = RT.prefetch_center
RT.playing = lambda: True
RT.refresh_targets(bpy.context)
c_play = RT.prefetch_center
del RT.playing
rows("prefetch centre while hovering %s, after a retarget during playback %s (the hover is dropped by tick during playback)" % (c_hover, c_play), True)
RT.eg.items = real_items

# hold-previous: a frame whose mesh never fills
gl = RT.drawer.ghosts
a = RT.cache.arms[sp.owner]
mn = RT.cache.mesh_arms[sp.owner][0]
mc = RT.cache.meshes[mn]
good = next(f for f in sorted(a.mats) if mc.valid.get(f, False))
bad = next(f for f in sorted(a.mats) if f != good and abs(f - good) > 3)
RT.pg_ = None
seen = []
real_part = D.GhostLayer._edit_part_bone


def rec_part(self, rt, sp_, f, rgba, cfg):
    if rgba is not None:
        seen.append(f)
    return real_part(self, rt, sp_, f, rgba, cfg)


D.GhostLayer._edit_part_bone = rec_part
RT.eg.items = lambda drag_point=None, now=None: [(sp.key, good, 1.0)]
with win.off.frame(win.view, win.proj):
    gl.draw_edit_ghost(RT, sc, RT.cfg)
mc.valid[bad] = False
RT.eg.items = lambda drag_point=None, now=None: [(sp.key, bad, 1.0)]
timeline = []
t0 = time.perf_counter()
for _ in range(9):
    seen.clear()
    mc.valid[bad] = False                              # it never fills
    with win.off.frame(win.view, win.proj):
        gl.draw_edit_ghost(RT, sc, RT.cfg)
    timeline.append((round(time.perf_counter() - t0, 2), list(seen)))
    time.sleep(0.12)
held_last = good in timeline[-1][1]
rows("frame %d never fills, the last good frame was %d: drawn frames over time %s" % (bad, good, timeline), not held_last, timeline)
RT.eg.items = lambda drag_point=None, now=None: []
with win.off.frame(win.view, win.proj):
    gl.draw_edit_ghost(RT, sc, RT.cfg)
RT.eg.items = lambda drag_point=None, now=None: [(sp.key, bad, 1.0)]
seen.clear()
with win.off.frame(win.view, win.proj):
    gl.draw_edit_ghost(RT, sc, RT.cfg)
rows("leave, then hover the same path at the unfilled frame again: drawn %s (the old frame %d must not come back)" % (seen, good), good not in seen)
D.GhostLayer._edit_part_bone = real_part
RT.eg.items = real_items
rows.done("d2_sweep_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
