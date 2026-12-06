"""Review 3 (woodendoll): independent check of the write-back error and of the dragged-joint miss.
Same skeleton, controls and writer as run_rig.py (final mapping read from the agent's results/run_woodendoll.json), but the error is
measured three ways each step:
  A  heads of the original pose bones (what run_rig.py reads)
  B  heads of the EVALUATED armature's pose bones with the evaluated object matrix
  C  the evaluated character mesh: every vertex weighted >= 0.999 to one bone, against the solver's rigid prediction
     P_j + W_j (v_rest - P0_j) of the joint that owns the bone (nearest mapped ancestor); also bone rotation error vs W_j
Plus the solver alone (claim 5): per step |solver joint - target|; at the end, extra solves at the final target; a run with the drag
weight equal to the pin weight; D5 without the hand pins.
Run: bforartists.exe -b --factory-startup --disable-autoexec --python rv3_wb.py -- <out.json>"""
import bpy, sys, os, json, math, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(os.path.dirname(HERE)); SP = os.path.dirname(P2)
sys.path.insert(0, P2); sys.path.insert(0, SP)
import rigio
rigio.RIGS["woodendoll"] = dict(path=os.path.join(P2, "work", "woodendoll.blend"), kind="blend")
from writer import build_skeleton, Writer, make_drag_gen, STEPS
from skel import Pose
from solvers import M2DLS
import guess as G
out = sys.argv[sys.argv.index("--") + 1]
rigio.open_rig("woodendoll"); rig = rigio.find_armature(); pb = rig.pose.bones; bones = rig.data.bones; vl = bpy.context.view_layer
run = json.load(open(os.path.join(P2, "results", "run_woodendoll.json")))
fb = {j: tuple(v) for j, v in run["final"]["bone"].items()}; fc = run["final"]["ctrl"]; translate = run["final"]["translate"]
def reset_pose():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    rig.update_tag(); vl.update()
reset_pose()
S, X = build_skeleton(rig, {j: fb[j] for j in G.JOINTS_BODY}, fc, os.path.join(HERE, "skel_rv3.json"))
X["org"] = {j: S.org[i] for i, j in enumerate(S.names)}; X["org_hips"] = S.org[0]
S.dof_joints = [i for i in S.dof_joints if S.names[i] not in X["locked"]]; S.total_dof -= 3 * len(X["locked"])
K = X["K"]
# bone -> owning joint (first unlocked joint whose deform bone is the bone or its nearest mapped ancestor)
org2j = {}
for i, n in enumerate(S.names):
    if "_end" in n or n in X["locked"]: continue
    org2j.setdefault(S.org[i], i)
def owner(b):
    while b is not None:
        if b.name in org2j: return org2j[b.name]
        b = b.parent
    return None
mesh = bpy.data.objects["Doll char"]
gname = {g.index: g.name for g in mesh.vertex_groups}
vsel = {}
for v in mesh.data.vertices:
    gs = [(gname[g.group], g.weight) for g in v.groups if g.weight > 1e-4]
    if len(gs) == 1 and gs[0][1] >= 0.999 and gs[0][0] in bones:
        vsel.setdefault(gs[0][0], []).append(v.index)
def mesh_world():
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    a = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", a); a = a.reshape(-1, 3); M = np.array(ev.matrix_world)
    ev.to_mesh_clear(); return (M[:3, :3] @ a.T).T + M[:3, 3]
V0 = mesh_world() * K
def eval_heads():
    dg = bpy.context.evaluated_depsgraph_get(); e = rig.evaluated_get(dg); Mw = np.array(e.matrix_world)
    return {b.name: ((Mw[:3, :3] @ np.array(e.pose.bones[b.name].head) + Mw[:3, 3]) * K, Mw[:3, :3] @ np.array(e.pose.bones[b.name].matrix)[:3, :3]) for b in bones}
H0 = eval_heads()
def run(dname, w_drag=3.0, drop_hand_pins=False, extra_solves=60):
    reset_pose()
    pins, dj, tgs, dinfo = make_drag_gen(S, dname)
    if drop_hand_pins: pins = [(j, p) for j, p in pins if not S.names[j].startswith("hand")]
    W = Writer(rig, S, X, fc, translate)
    sol = M2DLS(S, vec=True, drag_clamp=0.10 * dinfo["drag_scale"], w_drag=w_drag); pose = Pose(S)
    eA, eB, eC, eRot, sv, rigdrag, perbone = [], [], [], [], [], [], {}
    for k in range(STEPS):
        pose = sol.solve(pose, pins, (dj, tgs[k]))
        if W.write(pose): W.write(pose)
        vl.update()
        sv.append(float(np.linalg.norm(pose.P[dj] - tgs[k]) * 1e3))
        if k % 10 and k != STEPS - 1: continue          # full checks every 10th step and the last
        joints = [j for j in range(S.N) if "_end" not in S.names[j]]
        eA.append(max(np.linalg.norm(W.read_joint(j) - pose.P[j]) for j in joints) * 1e3)
        Hh = eval_heads()
        def headB(j):
            b = S.org[j]; h = Hh[b][0]
            if S.names[j] in X["locked"]:
                e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); Mw = np.array(e.matrix_world)
                h = (h + (Mw[:3, :3] @ np.array(e.pose.bones[b].tail) + Mw[:3, 3]) * K) / 2
            return h
        eB.append(max(np.linalg.norm(headB(j) - pose.P[j]) for j in joints) * 1e3)
        rigdrag.append(float(np.linalg.norm(headB(dj) - tgs[k]) * 1e3))
        Vw = mesh_world() * K; worst = 0.0; rworst = 0.0
        for bn, idx in vsel.items():
            j = owner(bones[bn])
            if j is None: continue
            pred = pose.P[j] + (pose.W[j] @ (V0[idx] - S.P0[j]).T).T
            d = float(np.linalg.norm(Vw[idx] - pred, axis=1).max() * 1e3); worst = max(worst, d)
            perbone[bn] = max(perbone.get(bn, 0.0), d)
        for bn in set(S.org):
            j = owner(bones[bn]); Rd = Hh[bn][1] @ H0[bn][1].T @ pose.W[j].T
            Rd = Rd / np.cbrt(np.linalg.det(Rd)); ang = math.degrees(math.acos(max(-1, min(1, (np.trace(Rd) - 1) / 2)))); rworst = max(rworst, ang)
            perbone["rot:" + bn] = max(perbone.get("rot:" + bn, 0.0), ang)
        eC.append(worst); eRot.append(rworst)
    # solver alone, more effort at the last target
    p2 = pose
    for _ in range(extra_solves): p2 = sol.solve(p2, pins, (dj, tgs[-1]))
    pin_err_after = max(np.linalg.norm(p2.P[j] - p) for j, p in pins) * 1e3
    f = lambda a: dict(mean=round(float(np.mean(a)), 3), max=round(float(np.max(a)), 3))
    return dict(drag=dname, w_drag=w_drag, drop_hand_pins=drop_hand_pins, A_orig_heads_worst=f(eA), B_eval_heads_worst=f(eB), C_mesh_vertex_worst=f(eC), bone_rot_err_deg_worst=f(eRot),
                solver_target_miss_mm=f(sv), solver_miss_last=round(sv[-1], 3), rig_drag_miss_sampled=f(rigdrag),
                extra=dict(n=extra_solves, miss_mm=round(float(np.linalg.norm(p2.P[dj] - tgs[-1]) * 1e3), 3), pin_err_mm=round(float(pin_err_after), 3),
                           at_limit=[S.names[j] for j in S.dof_joints if np.any(np.abs(p2.rv[j] - S.lo[j]) < 1e-3) or np.any(np.abs(p2.rv[j] - S.hi[j]) < 1e-3)]),
                perbone_top={k: round(v, 3) for k, v in sorted(perbone.items(), key=lambda kv: -kv[1])[:14]},
                vertices_checked=sum(len(v) for b, v in vsel.items() if owner(bones[b]) is not None))
R = dict(K=K, scale=X["scale"], height_raw=X["height_raw"], bones_with_rigid_vertices=sorted(vsel), runs=[])
for args in (("D1",), ("D3",), ("D5",)):
    r = run(*args); R["runs"].append(r); print("RUN", json.dumps(r)[:900], flush=True)
for kw in (dict(dname="D3", w_drag=300.0), dict(dname="D5", w_drag=300.0), dict(dname="D5", drop_hand_pins=True)):
    r = run(**kw); R["runs"].append(r); print("RUN", json.dumps(r)[:600], flush=True)
reset_pose()
json.dump(R, open(out, "w"), indent=1, default=str)
print("WB done")
