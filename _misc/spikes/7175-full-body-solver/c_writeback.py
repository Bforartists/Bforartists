"""Phase C: solve a drag and write the result to the generated Rigify rig using only its own FK controls.
Main route 'fk1' (one rig update per step): torso location + the four spine_fk rotations, neck, head, shoulders, FK arm and leg chains.
All parent frames (neck, head, shoulders, leg roots) are PREDICTED from rest matrices and the two copy-rotation constraints
(MCH-ROT-neck at its influence, MCH-ROT-head at its influence); after the update the prediction is compared with the evaluated frames.
Comparison routes: 'fk2' = same targets, but an update after the spine write and the frames read from the evaluated rig (two updates);
'hipschest2' = the first route of this spike (hips + chest controls, two updates).
Reads DEF- bones back and compares with the solver. Counts constraints/bones/custom properties before and after.
Note: this switches the four limbs to FK (IK_FK = 1.0), a state change an animator would see; it is restored at the end of this script.
Run: bforartists.exe -b --factory-startup rig.blend --python c_writeback.py [-- diag]
Headless numbers: no drawing.
"""
import bpy, sys, os, time, math, json
import numpy as np
from mathutils import Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(bpy.data.filepath)))
from common import save_result, stats
from drags import *
from solvers import *
from meshgen import build_mesh

rig = bpy.data.objects["rig"]; vl = bpy.context.view_layer
pb = rig.pose.bones; bones = rig.data.bones
S = Skel(); ix = S.idx
SIDES = ("L", "R")
LIMB_PARENTS = ["upper_arm_parent.L", "upper_arm_parent.R", "thigh_parent.L", "thigh_parent.R"]
IKFK0 = {n: float(pb[n]["IK_FK"]) for n in LIMB_PARENTS}

def fingerprint():
    props = {p.name: sorted(k for k in p.keys()) for p in pb}
    return dict(bones=len(bones), pose_bones=len(pb), constraints=sum(len(p.constraints) for p in pb),
                drivers=(len(rig.animation_data.drivers) if rig.animation_data else 0) + (len(rig.data.animation_data.drivers) if rig.data.animation_data else 0),
                bone_names=sorted(b.name for b in bones), pose_bone_custom_props=props, object_props=sorted(rig.keys()),
                armature_props=sorted(rig.data.keys()), bone_collections=len(rig.data.collections_all))
fp0 = fingerprint()

REST = {b.name: np.array(b.matrix_local.to_3x3()) for b in bones}
def posed_rot(n): return np.array(pb[n].matrix.to_3x3())
def set_rot(name, B):
    p = pb[name]; q = Matrix(B.tolist()).to_quaternion()
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = q
    elif p.rotation_mode == 'AXIS_ANGLE': a, ang = q.to_axis_angle(); p.rotation_axis_angle = (ang, *a)
    else: p.rotation_euler = q.to_euler(p.rotation_mode)      # shoulder controls use YXZ Euler
def basis(name, Rpar_pose, Rtarget):
    p = bones[name].parent.name
    return REST[name].T @ REST[p] @ Rpar_pose.T @ Rtarget
def child_pose(parent_pose, parent_name, name):      # helper bones that only copy scale follow their parent rigidly
    return parent_pose @ REST[parent_name].T @ REST[name]
def ang(Ra, Rb): return float(np.degrees(rot_angle(Ra, Rb)))
def blend(Ra, Rb, t):
    return np.array(Matrix(Ra.tolist()).to_quaternion().slerp(Matrix(Rb.tolist()).to_quaternion(), t).to_matrix())
def reset_pose():
    """Rest pose; limbs stay in FK (IK_FK = 1.0) until restore_ikfk()."""
    for p in pb: p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0)
    for n in LIMB_PARENTS: pb[n]["IK_FK"] = 1.0
    vl.update()
def restore_ikfk():
    for p in pb: p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0)
    for n, v in IKFK0.items(): pb[n]["IK_FK"] = v
    vl.update()

s2_rest = np.array(bones["ORG-spine.002"].head_local)
infl_neck = pb["MCH-ROT-neck"].constraints["Copy Rotation"].influence      # driven by torso["neck_follow"]
infl_head = pb["MCH-ROT-head"].constraints["Copy Rotation"].influence      # driven by torso["head_follow"]
FOLLOW = dict(neck_follow=float(pb["torso"]["neck_follow"]), head_follow=float(pb["torso"]["head_follow"]), infl_neck=infl_neck, infl_head=infl_head)

def write_limbs(W, fr, Rs_fn=None):
    Rn = W[ix["neck"]] @ REST["neck"]
    set_rot("neck", basis("neck", fr["rneck"], Rn))
    if "rhead" not in fr: fr["rhead"] = blend(child_pose(Rn, "neck", "MCH-ROT-head"), REST["torso"], infl_head)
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

def write_spinefk(pose, mode):
    """fk1 / fk2: torso location + four spine_fk rotations. Returns (timings, frames used, predicted frames)."""
    W = pose.W; tm = {}; t0 = time.perf_counter()
    pb["torso"].location = tuple(REST["torso"].T @ (pose.P[ix["spine2"]] - s2_rest))
    R001 = W[ix["spine1"]] @ REST["spine_fk.001"]
    set_rot("spine_fk.001", basis("spine_fk.001", REST["MCH-spine.001"], R001))
    Rsp = W[ix["hips"]] @ REST["spine_fk"]
    set_rot("spine_fk", basis("spine_fk", child_pose(R001, "spine_fk.001", "MCH-spine"), Rsp))
    R002 = W[ix["spine2"]] @ REST["spine_fk.002"]
    set_rot("spine_fk.002", basis("spine_fk.002", REST["MCH-spine.002"], R002))
    R003 = W[ix["spine3"]] @ REST["spine_fk.003"]
    set_rot("spine_fk.003", basis("spine_fk.003", child_pose(R002, "spine_fk.002", "MCH-spine.003"), R003))
    pred = dict(spine=child_pose(Rsp, "spine_fk", "ORG-spine"), spine3=child_pose(R003, "spine_fk.003", "ORG-spine.003"),
                rneck=blend(child_pose(R003, "spine_fk.003", "MCH-ROT-neck"), REST["torso"], infl_neck))
    tm["write1"] = time.perf_counter() - t0; tm["update1"] = 0.0
    if mode == "fk2":
        t1 = time.perf_counter(); vl.update(); tm["update1"] = time.perf_counter() - t1
        fr = dict(spine=posed_rot("ORG-spine"), spine3=posed_rot("ORG-spine.003"), rneck=posed_rot("MCH-ROT-neck"), rhead=posed_rot("MCH-ROT-head"))
    else:
        fr = dict(pred)
    t3 = time.perf_counter(); write_limbs(W, fr); tm["write2"] = time.perf_counter() - t3
    if mode == "fk1": pred["rhead"] = fr["rhead"]
    return tm, pred

class HipsChest:
    """First route of this spike: hips + chest controls, two updates, torso shifted so the pelvis lands on the solver's."""
    def write(self, pose):
        W = pose.W; tm = {}; t0 = time.perf_counter(); Rt = REST["torso"]; d = pose.P[0] - S.P0[0]
        pb["torso"].location = tuple(Rt.T @ d)
        set_rot("hips", basis("hips", Rt, W[ix["hips"]] @ REST["hips"])); set_rot("chest", basis("chest", Rt, W[ix["spine3"]] @ REST["chest"]))
        tm["write1"] = time.perf_counter() - t0
        t1 = time.perf_counter(); vl.update(); tm["update1"] = time.perf_counter() - t1
        fr = dict(spine=posed_rot("ORG-spine"), spine3=posed_rot("ORG-spine.003"), rneck=posed_rot("MCH-ROT-neck"), rhead=posed_rot("MCH-ROT-head"))
        e = pose.P[0] - np.array(pb["ORG-spine"].head)
        pb["torso"].location = tuple(Rt.T @ (d + e))
        t3 = time.perf_counter(); write_limbs(W, fr); tm["write2"] = time.perf_counter() - t3
        return tm, None

READ = {"foot_L": "DEF-foot.L", "foot_R": "DEF-foot.R", "hand_R": "DEF-hand.R", "hand_L": "DEF-hand.L", "toe_L": "DEF-toe.L", "toe_R": "DEF-toe.R", "hips": "DEF-spine"}
JOINTS_ORG = [(n, S.org[i]) for i, n in enumerate(S.names) if not S.is_end[i]]
def read_def(j): return np.array(pb[READ[S.names[j]]].head)
def make_touch(ob):
    def touch():
        dg = bpy.context.evaluated_depsgraph_get(); return ob.evaluated_get(dg).data.vertices[0].co[0]
    return touch

def run(method, mode, drag_name, mesh_ob=None):
    reset_pose()
    if method == "M2": sol = M2DLS(S, vec=True)
    else: sol = M1PBD(S, vec=False)
    pins, dj, tg, info = make_drag(S, drag_name)
    hc = HipsChest(); pose = Pose(S); touch = make_touch(mesh_ob) if mesh_ob else None
    T = {k: [] for k in ("solve", "write1", "update1", "write2", "update2", "total")}
    E = {"pin_vs_pin": [], "drag_vs_target": [], "drag_vs_solver": [], "pin_vs_solver": [], "worst_org_joint_vs_solver": []}
    PD = {k: [] for k in ("spine", "spine3", "rneck", "rhead")}
    base = {n: float(np.linalg.norm(read_def(ix[n]) - S.P0[ix[n]]) * 1e3) for n in ("foot_L", "foot_R", "hand_R", "hips")}
    for k in range(STEPS):
        ts = time.perf_counter()
        pose = sol.solve(pose, pins, (dj, tg[k])); t1 = time.perf_counter()
        tm, pred = hc.write(pose) if mode == "hipschest2" else write_spinefk(pose, mode)
        t2 = time.perf_counter()
        if touch: touch()
        else: vl.update()
        t3 = time.perf_counter()
        T["solve"].append(t1 - ts); T["write1"].append(tm["write1"]); T["update1"].append(tm["update1"]); T["write2"].append(tm["write2"])
        T["update2"].append(t3 - t2); T["total"].append(t3 - ts)
        # ---- read-back (test only, not part of the step cost)
        if pred is not None and mode == "fk1":
            ev = dict(spine=posed_rot("ORG-spine"), spine3=posed_rot("ORG-spine.003"), rneck=posed_rot("MCH-ROT-neck"), rhead=posed_rot("MCH-ROT-head"))
            for n_ in PD: PD[n_].append(ang(ev[n_], pred[n_]))
        feet = [(j, p) for j, p in pins if S.names[j].startswith("foot")]
        E["pin_vs_pin"].append(max(np.linalg.norm(read_def(j) - p) for j, p in feet))
        E["pin_vs_solver"].append(max(np.linalg.norm(read_def(j) - pose.P[j]) for j, p in feet))
        if S.names[dj] in READ:
            dv = read_def(dj); E["drag_vs_target"].append(np.linalg.norm(dv - tg[k])); E["drag_vs_solver"].append(np.linalg.norm(dv - pose.P[dj]))
        for jn in ("hand_L", "hand_R"):
            if any(j == ix[jn] for j, _ in pins): E.setdefault("hand_pin_vs_pin", []).append(np.linalg.norm(read_def(ix[jn]) - dict(pins)[ix[jn]]))
        E["worst_org_joint_vs_solver"].append(max(np.linalg.norm(np.array(pb[o].head) - pose.P[ix[n]]) for n, o in JOINTS_ORG))
    out = dict(method=method, mode=mode, drag=drag_name, mesh=bool(mesh_ob), rest_baseline_def_vs_joint_mm=base)
    out["ms"] = {k: stats(np.array(v) * 1e3) for k, v in T.items()}
    tot = np.array(T["total"]) * 1e3
    out["steps_per_second_median"] = float(1e3 / np.median(tot)); out["steps_per_second_p95"] = float(1e3 / np.percentile(tot, 95))
    out["err_mm"] = {k: dict(mean=float(np.mean(v) * 1e3), median=float(np.median(v) * 1e3), p95=float(np.percentile(v, 95) * 1e3), max=float(np.max(v) * 1e3)) for k, v in E.items() if len(v)}
    if PD["spine"]: out["predicted_vs_evaluated_frame_deg"] = {k: dict(mean=float(np.mean(v)), max=float(np.max(v))) for k, v in PD.items()}
    return out

results = []
cfgs = [("M2", "fk1", ["D1", "D2", "D3", "D4", "D5", "D6"]), ("M2", "fk2", ["D1", "D3", "D5"]), ("M2", "hipschest2", ["D1", "D5"]), ("M1", "fk1", ["D1", "D3"])]
for method, mode, drags in cfgs:
    for dn in drags:
        r = run(method, mode, dn); results.append(r); e = r["err_mm"]
        print(method, mode, dn, "total ms med %.2f p95 %.2f | solve %.2f upd1 %.2f upd2 %.2f write %.2f | feet err mean/max %.3f/%.3f mm; worst ORG joint %.3f/%.3f; drag %s" % (
            r["ms"]["total"]["median"], r["ms"]["total"]["p95"], r["ms"]["solve"]["median"], r["ms"]["update1"]["median"], r["ms"]["update2"]["median"],
            r["ms"]["write1"]["median"] + r["ms"]["write2"]["median"], e["pin_vs_pin"]["mean"], e["pin_vs_pin"]["max"], e["worst_org_joint_vs_solver"]["mean"], e["worst_org_joint_vs_solver"]["max"],
            ("%.2f/%.2f" % (e["drag_vs_target"]["mean"], e["drag_vs_target"]["max"])) if "drag_vs_target" in e else "-"), flush=True)
        if "predicted_vs_evaluated_frame_deg" in r: print("   predicted vs evaluated frames (deg mean/max):", {k: "%.5f/%.5f" % (v["mean"], v["max"]) for k, v in r["predicted_vs_evaluated_frame_deg"].items()}, flush=True)
reset_pose()
ob, v, f, nb = build_mesh(rig, 100000, "standin100k")
for method, mode, drags in (("M2", "fk1", ["D1", "D3", "D5"]), ("M2", "fk2", ["D1"])):
    for dn in drags:
        r = run(method, mode, dn, ob); r["mesh_verts"] = v; results.append(r)
        print("MESH100k", method, mode, dn, "total ms med %.2f p95 %.2f | solve %.2f upd1 %.2f upd2(+mesh) %.2f | feet err mean/max %.3f/%.3f" % (
            r["ms"]["total"]["median"], r["ms"]["total"]["p95"], r["ms"]["solve"]["median"], r["ms"]["update1"]["median"], r["ms"]["update2"]["median"],
            r["err_mm"]["pin_vs_pin"]["mean"], r["err_mm"]["pin_vs_pin"]["max"]), flush=True)
bpy.data.objects.remove(ob)
restore_ikfk()
fp1 = fingerprint()
chk = {k: (fp0[k] == fp1[k]) for k in fp0}
ikfk_after = {n: float(pb[n]["IK_FK"]) for n in LIMB_PARENTS}
print("nothing added check:", chk, "IK_FK before/after", IKFK0, ikfk_after)
save_result("C_writeback", dict(runs=results, follow_constraints=FOLLOW, nothing_added=dict(
    before=dict(bones=fp0["bones"], constraints=fp0["constraints"], drivers=fp0["drivers"]), after=dict(bones=fp1["bones"], constraints=fp1["constraints"], drivers=fp1["drivers"]),
    identical=chk, ikfk_before=IKFK0, ikfk_after=ikfk_after,
    note="The write switches the four limbs to FK (IK_FK = 1.0), a visible state change; this script restores the original values and the rest pose at the end. Nothing saved.")))
