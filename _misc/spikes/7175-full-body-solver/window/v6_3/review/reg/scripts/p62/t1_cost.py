"""V62 (item 1): what an explicit edit costs per frame: first visit of every held quarter frame, before the edit and after it (frames within the fade: two solves), and a second visit (cache). args: <out> <kind> <ctrl> <frame> <deg>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND, CTRL, FRAME, DEG = A[0], A[1], A[2], float(A[3]), float(A[4])
open_scene(KIND, OUT); rv.autokey(False); f = int(FRAME); rv.enter(); tick(3)
def visit(frames):
    ts = []
    for t in frames:
        t0 = time.perf_counter(); rv.at(t); ts.append((time.perf_counter() - t0) * 1e3)
    return ts
near = [f - 3 + 0.25 * k for k in range(25)]; far = [x for x in FR() if abs(x - f) > 12][:24]
LIVE.mark_dirty(); LIVE.refresh(C()); b1 = visit(near); LIVE.CACHE.clear(); far_b = visit(far)
ed = edit_key(CTRL, f, DEG); a1 = after_key(CTRL, f, ed); LIVE.CACHE.clear(); rv.at(1); a_near = visit(near); a_near2 = visit(near); a_far = visit(far)
r = dict(near_before_first_ms=round(float(np.mean(b1)), 1), near_after_first_ms=round(float(np.mean(a_near)), 1), near_after_second_ms=round(float(np.mean(a_near2)), 2), near_after_first_max_ms=round(float(np.max(a_near)), 1), far_first_before_ms=round(float(np.mean(far_b)), 1), far_first_after_ms=round(float(np.mean(a_far)), 1))
info("cost per frame (ms)", r); finish("cost_%s" % KIND, r)
