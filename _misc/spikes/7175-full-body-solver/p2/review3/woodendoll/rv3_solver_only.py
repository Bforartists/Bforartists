"""Review 3: solver alone (no Blender) on the woodendoll skeleton saved by rv3_wb.py (skel_rv3.json). Per drag and drag weight:
drag miss and pin error over the whole drag. Run: python rv3_solver_only.py"""
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(os.path.dirname(HERE)); SP = os.path.dirname(P2)
sys.path.insert(0, P2); sys.path.insert(0, SP)
from skel import Skel, Pose
from solvers import M2DLS
from drags_gen import make_drag_gen
from drags import STEPS
S = Skel(os.path.join(HERE, "skel_rv3.json"))
lk = [S.idx["spine3"]]; S.dof_joints = [i for i in S.dof_joints if i not in lk]; S.total_dof -= 3
out = {}
for dn in ("D3", "D5"):
    for wd in (3.0, 30.0, 300.0):
        for hp in (True, False):
            if dn == "D3" and not hp: continue
            pins, dj, tgs, di = make_drag_gen(S, dn)
            if not hp: pins = [(j, p) for j, p in pins if not S.names[j].startswith("hand")]
            sol = M2DLS(S, vec=True, drag_clamp=0.10 * di["drag_scale"], w_drag=wd); pose = Pose(S); miss = []; pe = []; fe = []
            for k in range(STEPS):
                pose = sol.solve(pose, pins, (dj, tgs[k])); miss.append(np.linalg.norm(pose.P[dj] - tgs[k]) * 1e3)
                pe.append(max(np.linalg.norm(pose.P[j] - p) for j, p in pins) * 1e3)
                fe.append(max(np.linalg.norm(pose.P[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))) * 1e3)
            key = "%s w_drag=%g hand_pins=%s" % (dn, wd, hp)
            out[key] = dict(miss_mean=round(float(np.mean(miss)), 2), miss_max=round(float(np.max(miss)), 2), pin_err_max=round(float(np.max(pe)), 2), feet_pin_err_max=round(float(np.max(fe)), 2))
            print(key, out[key])
json.dump(out, open(os.path.join(HERE, "solver_only.json"), "w"), indent=1)
