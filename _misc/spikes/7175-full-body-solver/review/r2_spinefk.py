"""Review: write the solver's 4-joint spine to Rigify's own spine FK chain (spine_fk, spine_fk.001/.002/.003),
hips/chest left at rest, torso translated so the torso pivot (spine2) lands on the solver's spine2.
Mode 'fk2': two updates (frames for neck/head/shoulders read after update 1, as in the spike).
Mode 'fk1': one update, all parent frames predicted analytically (constraints on MCH-ROT-neck/head modelled).
Also re-runs the spike's own '2upd' mode for a same-session comparison. Read-only on files.
Run: bforartists.exe -b --factory-startup ../rig.blend --python r2_spinefk.py
"""
import bpy, sys, os, time
import numpy as np
from mathutils import Matrix, Quaternion
SP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SP)
from common import stats
from drags import *
from solvers import *

rig = bpy.data.objects["rig"]; vl = bpy.context.view_layer
pb = rig.pose.bones; bones = rig.data.bones
S = Skel(); ix = S.idx
REST = {b.name: np.array(b.matrix_local.to_3x3()) for b in bones}
def posed_rot(n): return np.array(pb[n].matrix.to_3x3())
def set_rot(name, B):
    p = pb[name]; q = Matrix(B.tolist()).to_quaternion()
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = q
    else: p.rotation_euler = q.to_euler(p.rotation_mode)
def basis(name, Rpar_pose, Rtarget):
    p = bones[name].parent.name
    return REST[name].T @ REST[p] @ Rpar_pose.T @ Rtarget
def child_pose(parent_pose, parent_name, name):
    return parent_pose @ REST[parent_name].T @ REST[name]
def ang(Ra, Rb):
    return float(np.degrees(rot_angle(Ra, Rb)))
def reset_pose():
    for p in pb: p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0)
    for s in ("L", "R"):
        pb["upper_arm_parent." + s]["IK_FK"] = 1.0; pb["thigh_parent." + s]["IK_FK"] = 1.0
    vl.update()
SIDES = ("L", "R")
s2_rest = np.array(bones["ORG-spine.002"].head_local)
neck_follow = float(pb["torso"]["neck_follow"]); head_follow = float(pb["torso"]["head_follow"])
infl_neck = pb["MCH-ROT-neck"].constraints["Copy Rotation"].influence
infl_head = pb["MCH-ROT-head"].constraints["Copy Rotation"].influence
print("neck_follow", neck_follow, "head_follow", head_follow, "copy-rot influence neck/head", infl_neck, infl_head)

def blend(Ra, Rb, t):
    qa = Matrix(Ra.tolist()).to_quaternion(); qb = Matrix(Rb.tolist()).to_quaternion()
    return np.array(qa.slerp(qb, t).to_matrix())

def write_fk(pose, mode, diag):
    W = pose.W; tm = {}
    t0 = time.perf_counter()
    pb["torso"].location = tuple(REST["torso"].T @ (pose.P[ix["spine2"]] - s2_rest))
    Rtorso = REST["torso"]               # torso only translated
    # lower spine (rooted at the torso pivot = spine2, pointing down)
    R001 = W[ix["spine1"]] @ REST["spine_fk.001"]
    set_rot("spine_fk.001", basis("spine_fk.001", REST["MCH-spine.001"], R001))
    Rsp = W[ix["hips"]] @ REST["spine_fk"]
    set_rot("spine_fk", basis("spine_fk", child_pose(R001, "spine_fk.001", "MCH-spine"), Rsp))
    R002 = W[ix["spine2"]] @ REST["spine_fk.002"]
    set_rot("spine_fk.002", basis("spine_fk.002", REST["MCH-spine.002"], R002))
    R003 = W[ix["spine3"]] @ REST["spine_fk.003"]
    set_rot("spine_fk.003", basis("spine_fk.003", child_pose(R002, "spine_fk.002", "MCH-spine.003"), R003))
    # predicted frames
    pred = dict(spine=child_pose(Rsp, "spine_fk", "ORG-spine"), spine3=child_pose(R003, "spine_fk.003", "ORG-spine.003"))
    rneck_prop = child_pose(R003, "spine_fk.003", "MCH-ROT-neck")
    pred["rneck"] = blend(rneck_prop, Rtorso, infl_neck)
    tm["write1"] = time.perf_counter() - t0
    if mode == "fk2":
        t1 = time.perf_counter(); vl.update(); tm["update1"] = time.perf_counter() - t1
        fr = dict(spine=posed_rot("ORG-spine"), spine3=posed_rot("ORG-spine.003"), rneck=posed_rot("MCH-ROT-neck"), rhead=posed_rot("MCH-ROT-head"))
        if diag is not None:
            diag.setdefault("spine", []).append(ang(fr["spine"], pred["spine"])); diag.setdefault("spine3", []).append(ang(fr["spine3"], pred["spine3"]))
            diag.setdefault("rneck", []).append(ang(fr["rneck"], pred["rneck"]))
    else:
        tm["update1"] = 0.0
        fr = pred
    t3 = time.perf_counter()
    Rn = W[ix["neck"]] @ REST["neck"]
    set_rot("neck", basis("neck", fr["rneck"], Rn))
    if mode != "fk2":
        fr["rhead"] = blend(child_pose(Rn, "neck", "MCH-ROT-head"), Rtorso, infl_head)
    elif diag is not None:
        diag.setdefault("rhead", []).append(ang(fr["rhead"], blend(child_pose(Rn, "neck", "MCH-ROT-head"), Rtorso, infl_head)))
    set_rot("head", basis("head", fr["rhead"], W[ix["head"]] @ REST["head"]))
    for s in SIDES:
        Rs = W[ix["clav_" + s]] @ REST["shoulder." + s]
        set_rot("shoulder." + s, basis("shoulder." + s, fr["spine3"], Rs))
        par = child_pose(Rs, "ORG-shoulder." + s, "MCH-upper_arm_parent." + s)
        for cn, jn in (("upper_arm_fk." + s, "uarm_" + s), ("forearm_fk." + s, "farm_" + s)):
            Rtg = W[ix[jn]] @ REST[cn]; set_rot(cn, basis(cn, par, Rtg)); par = Rtg
        par = child_pose(par, "forearm_fk." + s, "MCH-hand_fk." + s)
        Rtg = W[ix["hand_" + s]] @ REST["hand_fk." + s]; set_rot("hand_fk." + s, basis("hand_fk." + s, par, Rtg))
        par = child_pose(fr["spine"], "ORG-spine", "MCH-thigh_parent." + s)
        for cn, jn in (("thigh_fk." + s, "thigh_" + s), ("shin_fk." + s, "shin_" + s)):
            Rtg = W[ix[jn]] @ REST[cn]; set_rot(cn, basis(cn, par, Rtg)); par = Rtg
        par = child_pose(par, "shin_fk." + s, "MCH-foot_fk." + s)
        Rtg = W[ix["foot_" + s]] @ REST["foot_fk." + s]; set_rot("foot_fk." + s, basis("foot_fk." + s, par, Rtg)); par = Rtg
        par = child_pose(par, "foot_fk." + s, "MCH-toe_fk." + s)
        Rtg = W[ix["toe_" + s]] @ REST["toe_fk." + s]; set_rot("toe_fk." + s, basis("toe_fk." + s, par, Rtg))
    tm["write2"] = time.perf_counter() - t3
    return tm

READ = {"foot_L": "DEF-foot.L", "foot_R": "DEF-foot.R", "hand_R": "DEF-hand.R", "hand_L": "DEF-hand.L", "hips": "DEF-spine"}
JOINTS_ORG = [(n, S.org[i]) for i, n in enumerate(S.names) if not S.is_end[i]]

def run(mode, drag):
    reset_pose()
    sol = M2DLS(S, vec=True); pins, dj, tg, info = make_drag(S, drag)
    pose = Pose(S); diag = {} if mode == "fk2" else None
    T = {k: [] for k in ("solve", "write1", "update1", "write2", "update2", "total")}
    E = {"foot": [], "drag": [], "hands_pinned": [], "worst_joint": [], "spine3": [], "def_hand_R_vs_solver": []}
    for k in range(STEPS):
        ts = time.perf_counter()
        pose = sol.solve(pose, pins, (dj, tg[k])); t1 = time.perf_counter()
        tm = write_fk(pose, mode, diag)
        t2 = time.perf_counter(); vl.update(); t3 = time.perf_counter()
        T["solve"].append(t1 - ts); T["write1"].append(tm["write1"]); T["update1"].append(tm["update1"]); T["write2"].append(tm["write2"])
        T["update2"].append(t3 - t2); T["total"].append(t3 - ts)
        E["foot"].append(max(np.linalg.norm(np.array(pb[READ[S.names[j]]].head) - p) for j, p in pins if S.names[j] == "foot_L" or S.names[j] == "foot_R"))
        if S.names[dj] in READ: E["drag"].append(np.linalg.norm(np.array(pb[READ[S.names[dj]]].head) - tg[k]))
        E["def_hand_R_vs_solver"].append(np.linalg.norm(np.array(pb["DEF-hand.R"].head) - pose.P[ix["hand_R"]]))
        for j, p in pins:
            if S.names[j].startswith("hand"): E["hands_pinned"].append(np.linalg.norm(np.array(pb[READ[S.names[j]]].head) - p))
        E["worst_joint"].append(max(np.linalg.norm(np.array(pb[o].head) - pose.P[ix[n]]) for n, o in JOINTS_ORG))
        E["spine3"].append(np.linalg.norm(np.array(pb["ORG-spine.003"].head) - pose.P[ix["spine3"]]))
    out = {k: stats(np.array(v) * 1e3) for k, v in T.items()}
    err = {k: (float(np.mean(v) * 1e3), float(np.max(v) * 1e3)) for k, v in E.items() if v}
    print("%s %s | total med %.2f p95 %.2f | solve %.2f upd1 %.2f upd2 %.2f write %.2f" % (mode, drag, out["total"]["median"], out["total"]["p95"], out["solve"]["median"],
          out["update1"]["median"], out["update2"]["median"], out["write1"]["median"] + out["write2"]["median"]))
    print("     errors mm (mean/max):", {k: "%.3f/%.3f" % v for k, v in err.items()})
    if diag: print("     predicted vs evaluated parent frames, max deg:", {k: round(max(v), 5) for k, v in diag.items()})
    return out, err

DR = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["D1", "D3", "D5"]
for d in DR:
    for mode in ("fk2", "fk1"):
        run(mode, d)
reset_pose()
