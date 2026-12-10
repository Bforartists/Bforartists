"""REVIEW: chest drag with the hips pinned, solver only: which map setting or solver switch holds the spine still? usage: rr.sh <tag> <blend> chestdbg2.py -- <map.json>"""
import sys, os, json, math, copy
CODE = os.environ.get("PUPPET_CODE").replace("\\", "/")
for p_ in (CODE + "/solver", CODE): sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]; MP = A[0]
R = pp.Rig(MP, os.environ.get("TEMP")); S = R.S
chest = R.map["roles"]["chest"]; hips = R.map["roles"]["hips"]; dj = S.idx[chest]
R.clear_animation(); R.reset_pose("fk"); R.vl.update(); pose0 = R.read_pose()[0]
sv0 = copy.deepcopy(R.map["solver"])
def run(lab, solver_kw=None, pins=None, budget=None):
    slv = R.make_solver("puppet", **(solver_kw or {}))
    pins = [dict(joint=hips, kind="both")] if pins is None else pins
    s = pp.DragSession(R, slv, "fk", pinned=[]).press(pose0.copy(), dj, pin_specs=pins, locks=[], authored=False)
    t = pose0.P[dj] + 0.10 * R.fwd * R.K; p = s.move(t); R.clear_base()
    mv = float(np.linalg.norm(p.P[dj] - pose0.P[dj]) * 1e3 / R.K)
    tr = {n: round(math.degrees(float(np.linalg.norm(p.rv[S.idx[n]] - pose0.rv[S.idx[n]]))), 2) for n in ("spine1", "spine2", "spine3") if n in S.idx}
    print("V", lab.ljust(40), "chest moved %.1f mm of 100" % mv, tr, flush=True)
run("map as is")
R.map["solver"]["share_groups"] = []; run("no share_groups"); R.map["solver"] = copy.deepcopy(sv0)
R.map["solver"]["hold_orientation"] = []; run("no hold_orientation"); R.map["solver"] = copy.deepcopy(sv0)
R.map["solver"]["stiffness"] = {}; run("no stiffness"); R.map["solver"] = copy.deepcopy(sv0)
R.map["solver"]["share_groups"] = []; R.map["solver"]["hold_orientation"] = []; R.map["solver"]["stiffness"] = {}; run("none of the three"); R.map["solver"] = copy.deepcopy(sv0)
run("pin hips loc only", pins=[dict(joint=hips, kind="loc")])
run("pin hips rot only", pins=[dict(joint=hips, kind="rot")])
run("no pin", pins=[])
for sp in (0.0, 0.1, 0.3):
    try: run("spring=%g" % sp, solver_kw=dict(spring=sp))
    except Exception as e: print("V spring", sp, repr(e))
for w in (30.0, 3.0, 0.3):
    R.map["solver"]["share_w"] = w; run("share_w=%g" % w); R.map["solver"] = copy.deepcopy(sv0)
# equal turns cost nothing under the share rule: is the cost of the pose with spine1 = spine2 = the turn that reaches the target zero, and what does the solver do from there?
import solve_puppet as SP
print("TUNE", {k: getattr(SP, k) for k in dir(SP) if k.isupper()})
print("DONE")
