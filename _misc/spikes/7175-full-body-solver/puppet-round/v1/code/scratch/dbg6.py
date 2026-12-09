import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import puppet as pp, puppet_tests as pt
from drags_gen import character_frame
W = os.path.dirname(HERE)
R = pp.Rig(os.path.join(HERE, "maps", "rigify__biped_light.json"), os.path.join(W, "tmp"))
S = R.S; scene = bpy.context.scene if False else None
import bpy
scene = bpy.context.scene
solver = R.make_solver()
np.set_printoptions(precision=3, suppress=True)
fwd, lat, up = character_frame(S); H = R.height
R.reset_pose("fk"); held = dict(zip(("P","D"), R.joint_world()))
def mk(off):
    sc = dict(pinned=list(R.map["pins"]["default"]), drag_joint=0, targets=np.array([S.P0[0]+off*k for k in np.linspace(0,1,40)]))
    pose, pins, ms, _ = pp.solve_drag(R, solver, sc); return pose
A = mk(lat*0.07*H - up*0.05*H + fwd*0.03*H); B = mk(-lat*0.07*H - up*0.10*H - fwd*0.03*H)
items = R.plan("fk"); ctrls = [i[0] for i in items]
R.reset_pose("fk"); R.fit(A, "fk"); R.key_controls(ctrls, 1)
R.reset_pose("fk"); R.fit(B, "fk"); R.key_controls(ctrls, 20)
FR=int(os.environ.get('FR','10')); scene.frame_set(FR); R.update()
pose_f, P, D = R.read_pose()
print("read pose vs measured joints: max mm", np.linalg.norm(pose_f.P - P, axis=1).max()*1e3, [(S.names[i], round(np.linalg.norm(pose_f.P[i]-P[i])*1e3,2)) for i in np.argsort(-np.linalg.norm(pose_f.P-P,axis=1))[:4]])
pins_h = [(S.idx[jn], held["P"][S.idx[jn]].copy()) for pid in R.map["pins"]["default"] for jn in R.map["pins"]["parts"][pid]]
pins_f = pins_h + [(0, pose_f.P[0].copy())]
p = pose_f; pins_c = list(pins_f)
legc = {R.map["fk"][j]["control"] for ln, lm in R.map["limbs"].items() if ln.startswith("leg") for j in lm["joints"]}
leg_items = [it for it in items if it[0] in legc]
for rnd in range(3):
    for k in range(2): p = solver.solve(p, pins_c, None)
    print("round", rnd, "solver pin err (vs shifted target)", [round(np.linalg.norm(p.P[j]-t)*1e3,3) for j,t in pins_c], "vs held", [round(np.linalg.norm(p.P[j]-held['P'][j])*1e3,3) for j,t in pins_c[:-1]], "iters", p.iters, "rejected", p.info.get('rejected'), "capped", p.info.get('capped'))
    fr = R.fit(p, "fk", items=leg_items)
    Pm, Dm = R.joint_world()
    print("   fit", fr["updates"], [round(x,3) for x in fr["change_mm"]], "rig foot err", [round(np.linalg.norm(Pm[j]-held['P'][j])*1e3,3) for j,t in pins_c[:-1]], "rig-vs-puppet foot/shin/thigh L", [round(np.linalg.norm(Pm[S.idx[n]]-p.P[S.idx[n]])*1e3,3) for n in ("thigh_L","shin_L","foot_L")])
    pins_c = [(j, tq + (held["P"][j] - Pm[j])) for (j, tq) in pins_c[:-1]] + [pins_c[-1]]
