import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND, CTRL, FRAME, DEG = A[0], A[1], A[2], float(A[3]), float(A[4])
open_scene(KIND, OUT); rv.autokey(False); f = int(FRAME)
rv.enter(); tick(2)
ed = edit_key(CTRL, f, DEG); a1 = after_key(CTRL, f, ed)
ts = [f - 2 + 0.25 * k for k in range(17)]; names = list(R().S.names); jl = names.index("mixamorig:LeftHand.tip"); jh = names.index("mixamorig:Hips"); jsp = names.index("mixamorig:Spine2")
for t in ts:
    P = pose_at(t); w = EDIT.at(C(), t)
    print("DBG t=%.2f w=%s hips=%s lhand=%s spine2=%s miss=%.2f" % (t, [round(x[2], 2) for x in w], np.round(P[jh] * 1e3).astype(int).tolist(), np.round(P[jl] * 1e3).astype(int).tolist(), np.round(P[jsp] * 1e3).astype(int).tolist(), LIVE.S.get("miss", (0, 0))[1]))
