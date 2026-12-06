"""COPY of review2/rv_drive.py for the Body Mechanics rig (configs from drive_configs.json, paths changed only). Original docstring: drive a rig with the spike's own solver and writer, then correct what a rigger would correct with the rig's own
translatable controls. Nothing is saved; works on the working copies in review2/work (or libraries.load for files that do not open).

Run: bforartists.exe -b --factory-startup --python rv_drive.py -- <key> <blend path or ''> <out.json> <config name>

Per step:  spike write (1 or 2 updates, exactly as p2/writer.py)  ->  error E0
           then NIT residual iterations: for every 'position control' (joint, control) whose location is a real control channel,
           location += residual of its joint (relative to the nearest position-control ancestor), one rig update each -> E1..E_NIT
           corrections are kept from step to step (warm start), as an interactive tool would.
Also: mode 'one_update' = the spike write done once with stale parent matrices and one rig update (no second pass).
"""
import bpy, sys, os, json, time, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(HERE); SP = os.path.dirname(P2)
sys.path.insert(0, P2); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
from writer import build_skeleton, Writer, make_drag_gen
from skel import Pose
from solvers import M2DLS
from drags import STEPS
from mathutils import Matrix, Vector

a = sys.argv[sys.argv.index("--") + 1:]
key, src, out, cfg_name = a[0], (a[1] or None), a[2], a[3]
NIT = int(os.environ.get("BM_NIT", "3"))

import json as _j
CONFIGS = _j.load(open(os.path.join(HERE, "drive_configs.json")))
for _k, _v in CONFIGS.items():
    if "pos" in _v: _v["pos"] = [tuple(x) for x in _v["pos"]]
cfg = CONFIGS[cfg_name]

res = dict(key=key, src=src, cfg=cfg_name, blender=bpy.app.version_string)
res["open"] = open_rig(key, src)
rig = find_armature(); pb = rig.pose.bones; bones = rig.data.bones; vl = bpy.context.view_layer
bpy.context.view_layer.objects.active = rig
run = json.load(open(os.path.join(P2, "results", os.environ.get("BM_RUN", "run_%s.json" % key))))
final_bone = {j: tuple(v) for j, v in run["final"]["bone"].items()}
final_ctrl = dict(run["final"]["ctrl"]); translate = cfg.get("translate", run["final"]["translate"])
for j, c in cfg.get("ctrl", {}).items(): final_ctrl[j] = c
sw = run["switch_info"]
for limb, s in sw.items():
    if s.get("fk_value") is not None and "error" not in s: pb[s["bone"]][s["prop"]] = s["fk_value"]
rig.update_tag(); vl.update()

def reset_pose():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    vl.update()
reset_pose()
S, X = build_skeleton(rig, {j: final_bone[j] for j in final_bone}, final_ctrl, os.path.join(P2, "work", "skel_%s_%s.json" % (key, cfg_name)))
X["org"] = {j: S.org[i] for i, j in enumerate(S.names)}; X["org_hips"] = S.org[0]
S.dof_joints = [i for i in S.dof_joints if S.names[i] not in X["locked"]]; S.total_dof -= 3 * len(X["locked"])
Mw = X["Mw"]; Minv = np.linalg.inv(Mw); K = X["K"]
POS = cfg.get("pos", [])
res["locks"] = {c: tuple(bool(v) for v in pb[c].lock_location) for _, c in POS}

def anc_ctrl(c, ctrls):
    b = bones[c].parent
    while b:
        if b.name in ctrls: return b.name
        b = b.parent
    return None

def joint_arm(W, ji):
    """deform joint position in armature space (unscaled), as the spike reads it"""
    b = S.org[ji]; h = np.array(pb[b].head)
    if S.names[ji] in X["locked"]: h = (h + np.array(pb[b].tail)) / 2
    return h


def spine_override(W, pose):
    """Rigify spine weights measured with probe_gain.py: hips ctrl 1.0 on hips joint and thighs, 0.5 on spine1; chest 0.5 on spine2, 1.0 on spine3 and clavicles;
    torso 1.0 on everything. So absolute rotation targets (solver world rotations A=hips, B=spine1, C=spine3):
    hips control = A, torso = B A^T B (slerp(torso, hips, 0.5) = B), chest = C. Rn / R3 as in writer.Writer.write."""
    Rn = X["Rn"]; idx = S.idx
    A, B, C = pose.W[idx["hips"]], pose.W[idx["spine1"]], pose.W[idx["spine3"]]
    T = B @ A.T @ B
    for ctrl_, Wx in ((final_ctrl["hips"], T), (final_ctrl["spine1"], A), (final_ctrl["spine3"], C)):
        W.override[ctrl_] = (Rn.T @ Wx @ Rn @ W.R3[ctrl_], None)

def run_drag(dname, mode="fix"):
    reset_pose()
    pins, dj, tgs, dinfo = make_drag_gen(S, dname)
    W = Writer(rig, S, X, final_ctrl, translate)
    sol = M2DLS(S, vec=True, drag_clamp=0.10 * dinfo["drag_scale"]); pose = Pose(S)
    corr = {c: np.zeros(3) for _, c in POS}           # location offsets (control basis space), warm started across steps
    ctrls = [c for _, c in POS]; jof = {c: S.idx[j] for j, c in POS}
    E = {k: dict(worst=[], pins=[], drag=[]) for k in range(NIT + 1)}; T = dict(update=[], total=[]); nup = []
    jmax = {}
    for k in range(STEPS):
        t0 = time.perf_counter()
        pose = sol.solve(pose, pins, (dj, tgs[k]))
        if cfg.get("gain_spine"): spine_override(W, pose)
        stale = W.write(pose)
        for c in ctrls: pb[c].location = Vector(tuple(np.array(pb[c].location) + corr[c]))
        vl.update(); n = 1
        if stale and mode != "one_update":
            if cfg.get("gain_spine"): spine_override(W, pose)
            W.write(pose)
            for c in ctrls: pb[c].location = Vector(tuple(np.array(pb[c].location) + corr[c]))
            vl.update(); n = 2
        def measure(slot):
            rd = {j: W.read_joint(j) for j in range(S.N) if "_end" not in S.names[j]}
            E[slot]["worst"].append(max(np.linalg.norm(rd[j] - pose.P[j]) for j in rd))
            E[slot]["pins"].append(max(np.linalg.norm(rd[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))))
            E[slot]["drag"].append(np.linalg.norm(rd[dj] - tgs[k]))
            if slot == (NIT if ctrls else 0):
                for j in rd: jmax[S.names[j]] = max(jmax.get(S.names[j], 0.0), float(np.linalg.norm(rd[j] - pose.P[j]) * 1e3))
        measure(0)
        if ctrls:
            for it in range(1, NIT + 1):
                r = {}
                for c in ctrls:
                    ji = jof[c]
                    want = (Minv @ np.append(pose.P[ji] / K, 1.0))[:3]
                    r[c] = want - joint_arm(W, ji)
                for c in ctrls:
                    an = anc_ctrl(c, ctrls); d = r[c] - (r[an] if an else 0.0)
                    M = np.array(pb[c].matrix); B = np.array(pb[c].matrix_basis); base = M @ np.linalg.inv(B)
                    dl = base[:3, :3].T @ d
                    corr[c] = corr[c] + dl
                    pb[c].location = Vector(tuple(np.array(pb[c].location) + dl))
                vl.update(); n += 1
                measure(it)
        T["total"].append((time.perf_counter() - t0) * 1e3); nup.append(n)
    mm = lambda v: dict(mean=round(float(np.mean(v) * 1e3), 2), max=round(float(np.max(v) * 1e3), 2)) if v else None
    return dict(drag=dname, mode=mode, updates_per_step=float(np.mean(nup)), step_ms_median=round(float(np.median(T["total"])), 1),
                err_by_iteration={k: dict(worst=mm(v["worst"]), feet=mm(v["pins"]), dragged=mm(v["drag"])) for k, v in E.items() if v["worst"]},
                per_joint_max_mm_last={k: round(v, 1) for k, v in jmax.items()})

res["runs"] = []
for dn in ("D1", "D3", "D5"):
    r = run_drag(dn); res["runs"].append(r)
    print(key, cfg_name, dn, "upd/step", r["updates_per_step"], "ms", r["step_ms_median"], json.dumps(r["err_by_iteration"]), flush=True)
if cfg_name == "spike" or os.environ.get("ONE_UPDATE") == "1":
    for dn in ("D1", "D5"):
        r = run_drag(dn, mode="one_update"); res["runs"].append(r)
        print(key, cfg_name, dn, "ONE UPDATE", r["updates_per_step"], "ms", r["step_ms_median"], json.dumps(r["err_by_iteration"]), flush=True)
json.dump(res, open(out, "w"), indent=1, default=str)
print("done")
