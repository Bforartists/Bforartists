"""d_drags.py (own, helpers adapted from the earlier review script e2_eval.py): real drags of four roles (hand, hips, chest, foot) from hand-made starts on the rig itself.
Measured on the rig: dragged joint miss = the deform/read-bone joint position after the drag against press position + drag; pinned parts moved = every joint of every pinned part.
usage: bforartists -b --factory-startup <rig> --python d_drags.py -- <code dir> <map> <out json>"""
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


# extra starts beyond e2: body control turned 90, an FK control moved 40 mm
STARTS += [
    ("TORSO-Spine Z 90 (turn)", 0, 0, [("rot", "TORSO-Spine", 2, 90)]),
    ("FK-UpperArm.R moved 40 mm up", 0, 0, [("move", "FK-UpperArm.R", tuple(UP * 0.040))]),
    ("FK-Thigh.L moved 40 mm fwd", 0, 0, [("move", "FK-Thigh.L", tuple(FWD * 0.040))]),
]
ROLES = {"hand": FWD * 0.06 * H, "hips": -UP * 0.05 * H, "chest": (FWD * 0.05 - UP * 0.02) * H, "foot": (FWD * 0.06 + UP * 0.02) * H}
rows = []
for st in STARTS:
    for role, disp in ROLES.items():
        apply(st); P0 = joint_pts().copy(); pose = R.read_pose()[0]; j = R.role(role)
        pins = list(R.map["pins"]["default"])
        if role == "foot": pins = [p for p in pins if p != R.part_of(S.names[j])]
        try:
            sess = pp.DragSession(R, SLV, "keep", pinned=pins).press(pose.copy(), j); t0 = pose.P[j].copy()
            for k in np.linspace(0, 1, 21)[1:]: sess.move(t0 + disp * k); sess.write_step()
            sess.release()
        except Exception as ex:
            import traceback; traceback.print_exc(); rows.append(dict(start=st[0], role=role, error=repr(ex))); continue
        P1 = joint_pts()
        miss = float(np.linalg.norm(P1[j] * R.K - (P0[j] * R.K + disp)) * 1e3)
        pm = float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3)
        pinj = [S.idx[jn] for pid in pins for jn in R.map["pins"]["parts"][pid]]
        pmv = max(float(np.linalg.norm(P1[k] - P0[k]) * 1e3) for k in pinj)
        first = max(float(np.linalg.norm(P1[S.idx[R.map["pins"]["parts"][pid][0]]] - P0[S.idx[R.map["pins"]["parts"][pid][0]]]) * 1e3) for pid in pins)
        readerr = float(np.linalg.norm(pose.P - P0 * R.K, axis=1).max() * 1e3)
        rows.append(dict(start=st[0], role=role, pins=pins, rig_miss_mm=miss, puppet_miss_mm=pm, pinned_all_joints_moved_mm=pmv, pinned_ankle_moved_mm=first, read_error_mm=readerr))
        print("DRAG %-44s %-5s rig miss %7.2f (puppet %6.2f) pinned moved %7.2f (ankle %7.2f) | read error %.2f" % (st[0], role, miss, pm, pmv, first, readerr), flush=True)
res["drag"] = rows
json.dump(res, open(OUT, "w"), indent=1)
print("DONE")
