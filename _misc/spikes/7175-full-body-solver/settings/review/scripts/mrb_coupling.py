import sys, math, json, numpy as np
sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import lab
from solvers import M2DLS
for label, mode, kw, cls in (("before 300/3 rest46", "rest46", dict(scheme="soft", w_pin=300.0, w_drag=3.0), None), ("after 3000/30 anat45", "anat_ankle", dict(scheme="soft", w_pin=3000.0, w_drag=30.0), None)):
    for d in ("D1", "D3", "D5"):
        S = lab.load("MrBHead", mode=mode, ankle_dorsi=45.0)
        r, poses, tg = lab.run_case(S, d, kw, solver_cls=cls) if cls else lab.run_case(S, d, kw)
        i1, i2 = S.idx["spine1"], S.idx["spine2"]
        mis = [math.degrees(lab.ang(p.L[i1], p.L[i2])) for p in poses]
        s1 = [math.degrees(lab.ang(np.eye(3), p.L[i1])) for p in poses]; s2 = [math.degrees(lab.ang(np.eye(3), p.L[i2])) for p in poses]
        print(label, d, "coupling mismatch (spine2 local vs spine1 local) max %.1f deg mean %.1f | spine1 max %.1f spine2 max %.1f | drag miss mean %.1f" % (max(mis), np.mean(mis), max(s1), max(s2), r["drag_err_mm"]["mean"]), flush=True)
