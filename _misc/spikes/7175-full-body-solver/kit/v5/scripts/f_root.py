"""Stage 1 (f): the plain biped's root bone is both the rotating joint and the translate control. Three ways to describe it, on the plain biped A, with a root bone turned 30 deg and moved:
  A  4.1 format as it is: root in fk AND as translate (the translate item overwrites the rotation)           [code under test: PUPPET_CODE]
  B  4.1 with the plain-chain workaround: root only as one ik_target item, written by a Rig subclass (PlainRig)  [needs no new field]
  C  V5 format: translate.rotates = true, no subclass, no workaround                                           [needs the V5 code]
Measured per variant: a touch (zero-length drag of the hand), a hand drag of 150 mm; rig and mesh movement against the start, root bone rotation change, miss.
bforartists -b --factory-startup A.blend --python f_root.py -- <variant A|B|C> <out json>"""
import sys, os, json, math
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5")
CODE = os.environ.get("PUPPET_CODE", W + "/code").replace("\\", "/")
for p_ in (W + "/scripts", CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
from mathutils import Euler, Quaternion, Vector
import puppet as pp
import plain5
VAR, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
m = plain5.auto_map(arm, meshes); root = m["translate"]["control"]
if VAR == "A": m["translate"] = dict(control=root, anchor=root); m["fk"][root] = dict(control=root, gain=1.0)
elif VAR == "B": m["translate"] = None; del m["translate"]; m["plain_root"] = dict(control=root, joint=root)
SC = m["size"].pop("scale_m", None); m["_scale"] = SC
mp = os.environ["TEMP"] + "/map_%s.json" % VAR; json.dump(m, open(mp, "w"))
class PlainRig(pp.Rig):
    def __init__(self, a, b):
        super().__init__(a, b); self.scale = float(self.map["_scale"])
    def plan(self, mode):
        items = super().plan(mode); pr = self.map.get("plain_root")
        if pr: items.append((pr["control"], "ik_target", pr["joint"], 1.0)); items.sort(key=lambda it: self.depth[it[0]])
        return items
R = PlainRig(mp, os.environ["TEMP"]); S = R.S; ob = R.ob; pb = ob.pose.bones
mesh_ob = bpy.data.objects[meshes[0]]
def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh_ob.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(float)
solver = R.make_solver(); res = dict(variant=VAR, code=CODE, rows=[])
hand = S.idx["mixamorig:RightHand.tip"]
def rootrot(): 
    q = pb[root].rotation_quaternion if pb[root].rotation_mode == 'QUATERNION' else Euler(pb[root].rotation_euler, pb[root].rotation_mode).to_quaternion()
    return np.array(q)
for start in ("rest", "root_turn30_move"):
    for size_mm in (0.0, 150.0):
        R.reset_pose(None)
        if start != "rest":
            pr = pb[root]
            if pr.rotation_mode == 'QUATERNION': pr.rotation_quaternion = Quaternion((0, 0, 1), math.radians(30))
            else: pr.rotation_euler = Euler((0, 0, math.radians(30)), pr.rotation_mode)
            pr.location = Vector((0.02, -0.03, 0.02))
        R.vl.update(); pose = R.read_pose()[0]; P0 = R.joint_world()[0].copy(); X0 = mesh(); q0 = rootrot(); loc0 = np.array(pb[root].location)
        sess = pp.DragSession(R, solver, "fk", pinned=[]).press(pose.copy(), hand); t0 = sess.pose0.P[hand].copy(); d = np.array([0, -1.0, 0]) * size_mm * 1e-3 * R.K
        for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + d * k); sess.write_step()
        sess.release(); P1 = R.joint_world()[0]; X1 = mesh(); q1 = rootrot()
        tgt = P0[hand] + d
        row = dict(start=start, size_mm=size_mm, rig_joints_moved_max_mm=float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), mesh_moved_max_mm=float(np.linalg.norm(X1 - X0, axis=1).max() * 1e3),
                   hand_miss_mm=float(np.linalg.norm(P1[hand] - tgt) * 1e3), root_rot_change_deg=float(math.degrees(2 * math.acos(min(1.0, abs(float(q0 @ q1) / (np.linalg.norm(q0) * np.linalg.norm(q1))))))),
                   root_loc_change_mm=float(np.linalg.norm(np.array(pb[root].location) - loc0) * 1e3))
        res["rows"].append(row); print(VAR, row, flush=True)
json.dump(res, open(OUT, "w"), indent=1)
