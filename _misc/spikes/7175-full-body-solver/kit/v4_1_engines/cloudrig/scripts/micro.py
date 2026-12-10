"""micro.py (own, helpers adapted from the earlier review script e2_eval.py): a touch that the tool would not write (v4.1 writes nothing for it) hides damage that a tiny real drag shows.
From each start every non-tip joint is dragged 2 mm forward (4 moves) and released. The mesh and the deform bones may move by about 2 mm; more than 3 mm is damage from writing.
Also the keyed Euler case of the earlier review (FK-Hand.R keyed 170 to 230 deg, frames 1 and 21) with a 2 mm hips drag at frame 11 and the tool key step: mesh movement at frames 3 to 19.
usage: bforartists -b --factory-startup <rig> --python micro.py -- <code dir> <map> <out json>"""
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


STARTS += [
    ("TORSO-Spine Z 90 (turn)", 0, 0, [("rot", "TORSO-Spine", 2, 90)]),
    ("TORSO-Spine X 30 (turn)", 0, 0, [("rot", "TORSO-Spine", 0, 30)]),
    ("TORSO-Spine Y 30 (turn)", 0, 0, [("rot", "TORSO-Spine", 1, 30)]),
    ("TORSO-Spine Z 30 (turn), IK legs", 0, 1, [("rot", "TORSO-Spine", 2, 30)]),
    ("FK-UpperArm.R moved 30 mm up", 0, 0, [("move", "FK-UpperArm.R", tuple(UP * 0.030))]),
    ("FK-Thigh.L moved 40 mm fwd", 0, 0, [("move", "FK-Thigh.L", tuple(FWD * 0.040))]),
    ("FK-Spine moved 50 mm side", 0, 0, [("move", "FK-Spine", tuple(LAT * 0.050))]),
]
DIS = 0.002 * R.K  # 2 mm in puppet units
rows = []
for st in STARTS:
    apply(st); M0 = mesh_pts().copy(); D0 = deform_pts().copy(); worst = (0.0, None, 0.0)
    for g in [j for j in range(S.N) if not S.is_end[j]]:
        apply(st); pose = R.read_pose()[0]
        try:
            sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g); t0 = pose.P[g].copy()
            for k in (0.25, 0.5, 0.75, 1.0): sess.move(t0 + FWD * DIS * k); sess.write_step()
            sess.release()
        except Exception as ex:
            import traceback; traceback.print_exc(); continue
        dm = maxd(M0, mesh_pts()); dd = maxd(D0, deform_pts())
        if dm > worst[0]: worst = (dm, S.names[g], dd)
    rows.append(dict(start=st[0], worst_mesh_mm=worst[0], worst_grab=worst[1], deform_mm_at_that_grab=worst[2]))
    print("MICRO %-44s 2 mm drag: worst mesh change %8.2f mm (grab %s, deform %.2f)" % (st[0], worst[0], worst[1], worst[2]), flush=True)
res["micro"] = rows
# keyed Euler past 180 with a 2 mm drag at frame 11
out = {}
for label, ctl, e1, e21 in (("FK-Hand.R X keyed 170 to 230 deg", "FK-Hand.R", (170, 0, 0), (230, 0, 0)), ("FK-UpperArm.R Y past 90 (40,100,0) to (60,120,10)", "FK-UpperArm.R", (40, 100, 0), (60, 120, 10))):
    for gname in ("hips", "hand_R"):
        R.clear_animation(); zero(); set_state(0, 0); R.set_mode("fk"); sc.frame_set(1); vl.update()
        names = [it[0] for it in R.plan("fk")]
        pb[ctl].rotation_euler = [math.radians(v) for v in e1]; R.key_controls(names, 1, switch_props=False)
        pb[ctl].rotation_euler = [math.radians(v) for v in e21]; R.key_controls(names, 21, switch_props=False)
        before = {}
        for f in (3, 5, 8, 11, 14, 16, 19): sc.frame_set(f); before[f] = mesh_pts().copy()
        sc.frame_set(11); vl.update(); eb = [round(math.degrees(v), 1) for v in pb[ctl].rotation_euler]; pose = R.read_pose()[0]; g = S.idx[gname]
        sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g); t0 = pose.P[g].copy()
        for k in (0.25, 0.5, 0.75, 1.0): sess.move(t0 + FWD * DIS * k); sess.write_step()
        sess.release(); ea = [round(math.degrees(v), 1) for v in pb[ctl].rotation_euler]
        R.key_controls(sess.controls, 11, switch_props=False)
        mv = {}
        for f in (3, 5, 8, 11, 14, 16, 19): sc.frame_set(f); mv[f] = maxd(mesh_pts(), before[f])
        out["%s | 2 mm drag of %s" % (label, gname)] = dict(euler_frame11_before=eb, euler_frame11_after=ea, mesh_moved_mm_by_frame=mv)
        print("MICROKEY %-50s grab %-6s frame 11 euler %s -> %s | mesh moved at frames 3/5/8/11/14/16/19: %s" % (label, gname, eb, ea, " ".join("%.1f" % mv[f] for f in (3, 5, 8, 11, 14, 16, 19))), flush=True)
        R.clear_animation()
res["microkey"] = out
json.dump(res, open(OUT, "w"), indent=1)
print("DONE")
