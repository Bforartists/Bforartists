import sys, os, math, numpy as np
sys.path.insert(0,'scripts'); sys.path.insert(0,'code'); sys.path.insert(0,'code/p2')
import feas_d3 as F, lab
from scipy.optimize import minimize
from skel import log_b
from drags2 import make_drag_gen2
from drags_gen import character_frame
name="Rigify human (part 1)"
S = lab.load(name, mode="anat_ankle", ankle_dorsi=45.0)
cols, n = F.setup(S)
pins, dj, tg, info = make_drag_gen2(S, "D3")
fwd, lat, up = character_frame(S)
fj=[S.idx["foot_L"], S.idx["foot_R"]]
def dorsi(x):
    root, rv = F.unpack(S, cols, x); o=[]
    for j in fj:
        A, lo, hi, act, inf = S.rules[j]; o.append(math.degrees((A @ (S.Q[j] @ rv[j]))[0]) + inf["rest_flex_deg"])
    return np.array(o)
lb = np.full(n, -np.inf); ub = np.full(n, np.inf)
for j, c, k in cols:
    if k == 1: lb[c], ub[c] = S.hlo[j], S.hhi[j]
    else: lb[c:c + 3], ub[c:c + 3] = S.lo[j], S.hi[j]
# target: full depth, no lateral; hips height only
k = int(0.5*(len(tg)-1)); target = S.P0[0] - 0.35*info["drag_scale"]*up
for mode in ("full","height_only"):
  for back in (0.0, 0.15, 0.3):
    def eq(x):
        root, rv = F.unpack(S, cols, x); P, W, L = S.fk(root, rv)
        e = [P[j]-p for j,p in pins]
        d = P[0]-target
        e.append(np.array([d@up, d@lat]) if mode=="height_only" else d)
        return np.concatenate(e)
    x0 = np.zeros(n); x0[:3] = target - back*fwd
    z0 = np.append(x0, 60.0)
    cons=[dict(type="eq",fun=lambda z: eq(z[:-1])), dict(type="ineq",fun=lambda z: z[-1]-dorsi(z[:-1])), dict(type="ineq",fun=lambda z: dorsi(z[:-1])+50)]
    r = minimize(lambda z: z[-1] + 1e-3*np.sum(z[3:-1]**2), z0, method="SLSQP", constraints=cons, bounds=list(zip(lb,ub))+[(-90,120)], options=dict(maxiter=1000, ftol=1e-10))
    root, rv = F.unpack(S, cols, r.x[:-1]); P,W,L = S.fk(root, rv)
    print(mode, "start back", back, r.success, r.message[:40], "dorsi", np.round(dorsi(r.x[:-1]),1), "viol mm %.2f" % (np.abs(eq(r.x[:-1])).max()*1e3), "hips back mm %.0f" % ((P[0]-target)@(-fwd)*1e3))
