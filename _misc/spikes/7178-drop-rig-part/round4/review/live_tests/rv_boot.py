# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7178 round 4: start-up of a review test window. Loads the add-on copy (or round 3's copy when RV_BASE=1), registers it, and adds two
instruments that only observe: a POST_PIXEL draw handler that records every redraw of a 3D View with the drop preview's state (time, kind, target),
and a wrapper around the drop operator's search() that records how long each search blocked the window. Runs inside the window only."""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import live_lib as L
import bpy
if os.environ.get("RV_BASE") == "1":
    sys.path.insert(0, os.path.join(L.W, "baseline_v3"))
elif os.environ.get("RV_PATCHED") == "1":
    sys.path.insert(0, os.path.join(os.path.dirname(L.W), "code_patched"))      # the review's patched copy
import bfa_rigging
bfa_rigging.register()
from bfa_rigging import drop
L.log("RV BOOT add-on", os.path.relpath(os.path.dirname(bfa_rigging.__file__), L.W), "backend", __import__("gpu").platform.backend_type_get())
perf = time.perf_counter
FRAMES = []          # (t, kind, target, drop running)
SEARCHES = []        # (t start, ms, kind, target, reason)
SENDS = []           # (t, label) of the moves the test made


def _px():
    st = drop._preview["state"]
    FRAMES.append((perf(), st.get("kind"), L.target_of(st), bool(drop._session_handles)))


_h = bpy.types.SpaceView3D.draw_handler_add(_px, (), 'WINDOW', 'POST_PIXEL')
_orig_search = drop.BFA_RIG_OT_drop_part.search


def _search(self, context, event):
    t0 = perf()
    r = _orig_search(self, context, event)
    st = getattr(self, "state", {}) or {}
    SEARCHES.append((t0, (perf() - t0) * 1000.0, st.get("kind"), L.target_of(st), st.get("reason", "")))
    return r


drop.BFA_RIG_OT_drop_part.search = _search
EVENTS = []          # (t when the drop operator received it, type, x, y) of the mouse moves it processed
_orig_modal = drop.BFA_RIG_OT_drop_part.modal


def _modal(self, context, event):
    if event.type == 'MOUSEMOVE':
        EVENTS.append((perf(), event.type, event.mouse_x, event.mouse_y))
    return _orig_modal(self, context, event)


drop.BFA_RIG_OT_drop_part.modal = _modal


def mesh_under(x, y):
    """name of the mesh the cursor at window (x, y) is over (first hit, the scene's ray cast), else None; the same for both add-on versions"""
    from bfa_rigging import placement
    hit = drop.view3d_under_mouse(bpy.context.window_manager.windows[0], x, y)
    if hit is None:
        return None
    area, region, rv3d = hit
    o, d = drop.RegionView(region, rv3d).ray_at((x - region.x, y - region.y))
    hits = placement.all_hits(bpy.context.evaluated_depsgraph_get(), o, d, 1.0e4)
    b = placement.pick_body(bpy.context.evaluated_depsgraph_get(), hits, None)
    return b.name if b is not None else None


def stale_report(t0, t1, under):
    """for every redraw in [t0, t1]: the mesh under the last mouse move the operator had received before it (`under`: dict (x, y) -> mesh name) against
    the target the preview drew. -> dict(frames, stale (frames that drew another mesh than the one under the cursor), stale_ms (summed time such frames
    stayed on screen until the next redraw), longest_stale_ms)"""
    fr = frames_between(t0, t1)
    ev = [e for e in EVENTS if e[0] <= t1]
    out = dict(frames=len(fr), stale=0, stale_ms=0.0, longest_stale_ms=0.0, wrong_mesh_frames=0)
    for i, f in enumerate(fr):
        last = [e for e in ev if e[0] <= f[0]]
        if not last:
            continue
        m = under.get((int(last[-1][2]), int(last[-1][3])))
        nxt = fr[i + 1][0] if i + 1 < len(fr) else t1
        if m is not None and f[2] is not None and f[2] != m:
            out["stale"] += 1
            dur = (nxt - f[0]) * 1000.0
            out["stale_ms"] += dur
            out["longest_stale_ms"] = max(out["longest_stale_ms"], dur)
    out["stale_ms"] = round(out["stale_ms"], 1); out["longest_stale_ms"] = round(out["longest_stale_ms"], 1)
    return out


def mark(label):
    SENDS.append((perf(), label))


def frames_between(t0, t1):
    return [f for f in FRAMES if t0 <= f[0] <= t1]


def gap_stats(t0, t1):
    """largest and 95th percentile time between two redraws of the 3D view in [t0, t1] (ms): how long the window stood still"""
    fr = [f[0] for f in frames_between(t0, t1)]
    if len(fr) < 2:
        return dict(frames=len(fr), max_gap_ms=None, p95_gap_ms=None)
    g = sorted((b - a) * 1000.0 for a, b in zip(fr, fr[1:]))
    return dict(frames=len(fr), max_gap_ms=round(g[-1], 1), p95_gap_ms=round(g[int(0.95 * (len(g) - 1))], 1), median_gap_ms=round(g[len(g) // 2], 1))


def first_frame_with(t0, pred, t1=None):
    for f in FRAMES:
        if f[0] >= t0 and (t1 is None or f[0] <= t1) and pred(f):
            return f
    return None


def searches_between(t0, t1):
    return [s for s in SEARCHES if t0 <= s[0] <= t1]
