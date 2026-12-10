"""V60b (P5, hidden experiment): "contacts: live". No layer, no generated keys: a frame_change_post handler solves the current frame from the animator's interpolated pose with the contacts keyed on that frame and applies the result to the
pose bones (not keyed). History-free: every frame starts from that frame's own animation. The plant is cached per contact (E.plants) and dropped when the contact keys change (the tool's reenter). Not part of the product."""
import bpy, numpy as np
import puppet_v60 as V60

_ON = [False]; _BUSY = [False]; STATS = dict(calls=0, solved=0, ms=0.0)


def handler(scene, depsgraph=None):
    import time, puppet_v60_build as B
    c = V60._CORE[0]
    if c is None or not _ON[0] or _BUSY[0] or not getattr(c, "ready", False) or c.drag is not None: return
    E = c.contacts; f = scene.frame_current; STATS["calls"] += 1
    cons = [k for k in E.holding() if k["a"] <= f and (k["b"] is None or f <= k["e"])]
    if not cons: return
    _BUSY[0] = True; t0 = time.perf_counter()
    try:
        E.compute_plants(E.holding(), force=False)
        ctx = B.make_ctx(c, f, E.holding(), [], [k for k in E.read() if k["kind"] in ("stop", "lrot")])
        r = B.solve_at(ctx, float(f), here=True)
        if r is not None: c.R.restore(r["snap"]); c.R.vl.update(); STATS["solved"] += 1
    finally:
        _BUSY[0] = False; STATS["ms"] += (time.perf_counter() - t0) * 1e3


def enable(on):
    _ON[0] = bool(on); lst = bpy.app.handlers.frame_change_post
    if on and handler not in lst: lst.append(handler)
    if not on:
        while handler in lst: lst.remove(handler)
