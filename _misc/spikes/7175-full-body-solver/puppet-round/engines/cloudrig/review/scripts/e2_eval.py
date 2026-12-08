"""E2: one map variant, one code folder. The kit's Rig / solver / DragSession are the thing under test; every number is measured here
on the rig itself (deform bone heads and tails, evaluated mesh), with starts made by setting this rig's controls by name.
usage: bforartists -b --factory-startup <rig> --python e2_eval.py -- <code dir> <map> <out json> [parts: fit,touch,drag]"""
import sys, os, json, math, time
A = sys.argv[sys.argv.index("--") + 1:]
CODE, MAP, OUT = A[0], A[1], A[2]; PARTS = (A[3] if len(A) > 3 else "fit,touch,drag").split(",")
sys.path.insert(0, CODE); sys.path.insert(0, CODE + "/solver")
import bpy
import numpy as np
from mathutils import Matrix, Euler
import puppet as pp
FITMODE = os.environ.get("FITMODE", "fk")

ob = bpy.data.objects['CLOUD RIG BIPED Light']; pb = ob.pose.bones; vl = bpy.context.view_layer; sc = bpy.context.scene
mesh = bpy.data.objects['CLD BIPED Light']
R = pp.Rig(MAP, os.path.dirname(OUT) + "/../tmp"); S = R.S; H = R.height; HR = R.height / R.K
SLV = R.make_solver()
DEFB = [b.name for b in ob.data.bones if b.use_deform]
LIMBP = ('ik_left_arm', 'ik_right_arm', 'ik_left_leg', 'ik_right_leg')
res = dict(code=CODE, map=os.path.basename(MAP), puppet_sha=__import__("hashlib").sha256(open(CODE + "/puppet.py", "rb").read()).hexdigest())

def deform_pts():
    Mw = np.array(ob.matrix_world); return np.array([Mw[:3, :3] @ np.array(v) + Mw[:3, 3] for n in DEFB for v in (pb[n].head, pb[n].tail)])
def mesh_pts():
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); n = len(ev.data.vertices)
    a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a); Mo = np.array(mesh.matrix_world)
    return a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]
def joint_pts():
    """rig position of each puppet joint: head or tail of the deform bone the map names (m, world)"""
    Mw = np.array(ob.matrix_world); out = []
    for n in S.names:
        e = R.map["joints"][n]; p = pb[e["bone"]]; v = p.head if e["end"] == "head" else p.tail
        out.append(Mw[:3, :3] @ np.array(v) + Mw[:3, 3])
    return np.array(out)
def maxd(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)

def zero():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
PROPS0 = {k: pb['Properties'][k] for k in pb['Properties'].keys() if isinstance(pb['Properties'][k], (int, float))}
def set_state(spine_ik, limbs_ik, extra=None):
    for k, v in PROPS0.items(): pb['Properties'][k] = v
    pb['Properties']['Spine_ik'] = float(spine_ik)
    for k in LIMBP: pb['Properties'][k] = float(limbs_ik)
    for k, v in (extra or {}).items(): pb['Properties'][k] = type(pb['Properties'][k])(v)
def rot(c, ax, deg):
    p = pb[c]; m = Matrix.Rotation(math.radians(deg), 3, "XYZ"[ax]); p.rotation_euler = (p.rotation_euler.to_matrix() @ m).to_euler(p.rotation_mode, p.rotation_euler)
def move_world(c, dw):
    p = pb[c]; vl.update(); M = np.array(ob.matrix_world)[:3, :3] @ np.array(p.matrix)[:3, :3] @ np.linalg.inv(np.array(p.matrix_basis)[:3, :3])
    # head moves by (parent-space rotation) @ location for local-location bones; solve by finite difference instead (generic)
    l0 = np.array(p.location); h0 = head_w(c); J = np.zeros((3, 3))
    for i in range(3):
        v = l0.copy(); v[i] += 0.01; p.location = tuple(v); vl.update(); J[:, i] = (head_w(c) - h0) / 0.01
    p.location = tuple(l0 + np.linalg.solve(J, np.array(dw, float))); vl.update()
def head_w(c): return np.array(ob.matrix_world)[:3, :3] @ np.array(pb[c].head) + np.array(ob.matrix_world)[:3, 3]

FWD, UP, LAT = R.fwd, R.up, R.lat
STARTS = [
    ("rest, FK state", 0, 0, []),
    ("rest, stored state (all IK, Spine_ik 1)", 1, 1, []),
] + [("FK-Spine %s 30" % "XYZ"[a], 0, 0, [("rot", "FK-Spine", a, 30)]) for a in range(3)] \
  + [("FK-Chest %s 30" % "XYZ"[a], 0, 0, [("rot", "FK-Chest", a, 30)]) for a in range(3)] \
  + [("HipsLower-Spine %s 30" % "XYZ"[a], 0, 0, [("rot", "HipsLower-Spine", a, 30)]) for a in range(3)] \
  + [("CHST-Spine %s 30 (IK spine)" % "XYZ"[a], 1, 1, [("rot", "CHST-Spine", a, 30)]) for a in range(3)] \
  + [("HIP-Spine X 20 (FK)", 0, 0, [("rot", "HIP-Spine", 0, 20)]), ("HIP-Spine X 20 (IK spine)", 1, 1, [("rot", "HIP-Spine", 0, 20)]),
     ("TORSO-Spine Z 30 (turn)", 0, 0, [("rot", "TORSO-Spine", 2, 30)]),
     ("FK-Thigh.L X 30, FK-Knee.L X 40", 0, 0, [("rot", "FK-Thigh.L", 0, 30), ("rot", "FK-Knee.L", 0, 40)]),
     ("FK-UpperArm.L Y 30 + FK-Forearm.L X 60", 0, 0, [("rot", "FK-UpperArm.L", 1, 30), ("rot", "FK-Forearm.L", 0, 60)]),
     ("IK-Foot.L down 0.08 H (beyond reach)", 0, 1, [("move", "IK-Foot.L", tuple(-UP * 0.08 * HR))]),
     ("combined FK spine", 0, 0, [("rot", "FK-Spine", 0, 15), ("rot", "FK-Spine", 2, -10), ("rot", "FK-Chest", 0, 12), ("rot", "FK-Chest", 1, 15), ("rot", "HipsLower-Spine", 0, -10),
                                  ("rot", "FK-Neck", 0, 10), ("rot", "FK-UpperArm.R", 0, 25), ("rot", "FK-Forearm.R", 0, 30), ("rot", "FK-Thigh.L", 0, 20)]),
     ("combined IK spine (stored)", 1, 1, [("rot", "CHST-Spine", 0, 15), ("rot", "CHST-Spine", 2, -10), ("rot", "HIP-Spine", 0, 8), ("move", "IK-Hand.R", tuple(FWD * 0.06 * HR)), ("move", "TORSO-Spine", tuple(-UP * 0.03 * HR))]),
]
def apply(st):
    name, sp, li, ops = st; zero(); set_state(sp, li); vl.update()
    for op in ops:
        if op[0] == "rot": rot(op[1], op[2], op[3])
        else: move_world(op[1], op[2])
        vl.update()

def drag(pose, j, disp, n=20, mode="keep"):
    sess = pp.DragSession(R, SLV, mode).press(pose.copy(), j); t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release(); return sess

# ---- fit: the scenario drags from rest (FK state per the map), absolute fit (as check / t1) and the tool path (relative session)
if "fit" in PARTS:
    rows = []
    for scn, size in (("reach", 0.25), ("reach", 0.5), ("reach", 1.0), ("crouch", 0.5), ("step", 0.5), ("twist", 0.5)):
        zero(); set_state(PROPS0['Spine_ik'], 0); R.set_mode(FITMODE); vl.update()
        sp_state = float(pb['Properties']['Spine_ik'])
        pose0 = R.read_pose()[0]; s_ = R.scenario(scn, size, start=pose0)
        p_solved = pp.solve_drag(R, SLV, s_, pose0=pose0, mode=FITMODE)[0]
        R.fit(p_solved, FITMODE); ja = maxd(joint_pts() * R.K, p_solved.P); miss_abs = float(np.linalg.norm(joint_pts()[s_["drag_joint"]] * R.K - s_["targets"][-1]) * 1e3)
        zero(); set_state(PROPS0['Spine_ik'], 0); R.set_mode(FITMODE); vl.update()
        P0 = joint_pts().copy(); pose0 = R.read_pose()[0]
        sess = pp.DragSession(R, SLV, "keep", pinned=s_["pinned"]).press(pose0.copy(), s_["drag_joint"])
        for t in s_["targets"]: sess.move(t); sess.write_step()
        sess.release(); P1 = joint_pts()
        jt = maxd(P1 * R.K, sess.pose.P); miss = float(np.linalg.norm(P1[s_["drag_joint"]] * R.K - s_["targets"][-1]) * 1e3)
        pins = [S.idx[jn] for pid in s_["pinned"] if pid != sess.released for jn in R.map["pins"]["parts"][pid]]
        pinmv = max(float(np.linalg.norm(P1[k] - P0[k]) * 1e3) for k in pins) if pins else 0.0
        worst = S.names[int(np.argmax(np.linalg.norm(P1 * R.K - sess.pose.P, axis=1)))]
        rows.append(dict(scenario=scn, size=size, spine_ik=sp_state, abs_fit_joint_max_mm=ja, abs_fit_drag_miss_mm=miss_abs, tool_joint_max_mm=jt, tool_worst_joint=worst, tool_drag_miss_mm=miss,
                         tool_pinned_moved_mm=pinmv, puppet_miss_mm=float(np.linalg.norm(sess.pose.P[s_["drag_joint"]] - s_["targets"][-1]) * 1e3)))
        print("FIT %-7s %.2f abs fit joint max %7.2f (miss %6.2f) | tool path: rig vs puppet %7.2f at %-8s dragged joint miss %7.2f, pinned moved %6.2f, puppet miss %.2f" % (
            scn, size, ja, miss_abs, jt, worst, miss, pinmv, rows[-1]["puppet_miss_mm"]), flush=True)
    res["fit"] = rows; res["fitmode"] = FITMODE

# ---- touch: zero-length drag on every non-tip joint, from each start
if "touch" in PARTS:
    rows = []; grabs = [j for j in range(S.N) if not S.is_end[j]]
    for st in STARTS:
        worst_m = worst_d = 0.0; wg = None
        apply(st); M0 = mesh_pts(); D0 = deform_pts()
        for g in grabs:
            apply(st); pose = R.read_pose()[0]
            sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g); sess.move(pose.P[g].copy()); sess.write_step(); sess.release()
            dm = maxd(M0, mesh_pts()); dd = maxd(D0, deform_pts())
            if dm > worst_m: worst_m, wg = dm, S.names[g]
            worst_d = max(worst_d, dd)
        rows.append(dict(start=st[0], mesh_mm=worst_m, deform_mm=worst_d, worst_grab=wg))
        print("TOUCH %-44s mesh %8.2f deform %8.2f (worst grab %s)" % (st[0], worst_m, worst_d, wg), flush=True)
    res["touch"] = rows

# ---- real drags: hand 0.06 H forward, hips 0.05 H down, feet pinned, 20 moves, from each start
if "drag" in PARTS:
    rows = []
    for st in STARTS:
        for role, disp in (("hand", FWD * 0.06 * H), ("hips", -UP * 0.05 * H)):
            apply(st); P0 = joint_pts().copy(); pose = R.read_pose()[0]; j = R.role(role)
            sess = drag(pose, j, disp); P1 = joint_pts()
            miss = float(np.linalg.norm(P1[j] * R.K - (P0[j] * R.K + disp)) * 1e3)
            feet = [S.idx[R.map["pins"]["parts"][pid][0]] for pid in R.map["pins"]["default"]]
            fm = max(float(np.linalg.norm(P1[k] - P0[k]) * 1e3) for k in feet)
            pm = float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3)
            readerr = float(np.linalg.norm(pose.P - P0 * R.K, axis=1).max() * 1e3)
            rows.append(dict(start=st[0], role=role, rig_miss_mm=miss, puppet_miss_mm=pm, feet_moved_mm=fm, read_error_mm=readerr))
            print("DRAG %-44s %-5s rig miss %7.2f (puppet %6.2f) feet moved %7.2f | puppet read vs rig joints %.2f" % (st[0], role, miss, pm, fm, readerr), flush=True)
    res["drag"] = rows
json.dump(res, open(OUT, "w"), indent=1)
print("DONE")
