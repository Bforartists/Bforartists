import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND, CTRL, FRAME, DEG = A[0], A[1], A[2], float(A[3]), float(A[4])
open_scene(KIND, OUT); rv.autokey(False); f = int(FRAME)
rv.enter(); tick(2)
ed = edit_key(CTRL, f, DEG); a1 = after_key(CTRL, f, ed)
ts = [f - 4 + 0.25 * k for k in range(33)]
prev = None
for t in ts:
    P = pose_at(t); w = EDIT.at(C(), t); ch = R().channel_value(CTRL)
    print("DBG t=%.2f w=%s step=%s miss=%s ch_rotx=%.4f cerr=%s" % (t, [round(x[2], 3) for x in w], None if prev is None else dmax(prev, P), round(LIVE.S.get("miss", (0, 0))[1], 3), ch[4], contact_err(t)))
    prev = P
