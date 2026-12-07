"""live audit on the loaded doll: rotate / translate chosen controls by a LARGE step and report what the deform bones and the mesh do.
Everything is restored. Output JSON lines to stdout (prefix AUD)."""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Quaternion, Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
rigload.open_rig("doll"); rig = rigload.find_armature(None); bpy.context.view_layer.objects.active = rig
P = rig.pose.bones
mesh = bpy.data.objects["Doll char"]
vg = {g.index: g.name for g in mesh.vertex_groups}
# dominant vertex group per vertex
dom = []
for v in mesh.data.vertices:
    if v.groups:
        g = max(v.groups, key=lambda x: x.weight); dom.append(vg[g.group])
    else: dom.append(None)
dom = np.array(dom, dtype=object)
def evalmesh():
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    a = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get("co", a); n = len(me.vertices); ev.to_mesh_clear()
    return a.reshape(-1, 3)
def evalbones():
    dg = bpy.context.evaluated_depsgraph_get(); ev = rig.evaluated_get(dg)
    return {b.name: np.array(b.matrix) for b in ev.pose.bones}
def upd(): rig.update_tag(); bpy.context.view_layer.update()
upd(); M0 = evalmesh(); B0 = evalbones()
print("AUD mesh verts", len(M0), "orig", len(mesh.data.vertices))
def nudge(ctrl, kind, axis, amt):
    pb = P[ctrl]; q0 = pb.rotation_quaternion.copy(); l0 = pb.location.copy()
    if kind == "rot":
        ax = Vector([1.0 if i == axis else 0.0 for i in range(3)]); pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion(ax, amt) if False else Quaternion(ax, amt) @ pb.rotation_quaternion
    else:
        l = list(pb.location); l[axis] += amt; pb.location = l
    upd(); M1 = evalmesh(); B1 = evalbones()
    pb.rotation_quaternion = q0; pb.location = l0; upd()
    dv = np.linalg.norm(M1 - M0, axis=1)
    rep = dict(ctrl=ctrl, kind=kind, axis=axis, amt=amt, mesh_moved_frac=round(float((dv > 1e-4).mean()), 3), mesh_mean_disp=round(float(dv.mean()), 4))
    # which dominant groups moved
    groups = {}
    for g in set(dom[dom != None]):
        m = dom == g; groups[g] = float((dv[m] > 1e-4).mean())
    rep["leg_group_moved"] = {g: round(groups.get(g, 0), 2) for g in ("lap.L", "leg.L", "foot.L", "Toe.L", "lap.R.001", "waist", "body", "chest")}
    # bone orientation change (degrees) of chosen bones
    rd = {}
    for bn in ("waist", "body", "chest", "lap.L", "leg.L", "foot.L", "Toe.L", "arm.L", "palm.L"):
        R0 = B0[bn][:3, :3]; R1 = B1[bn][:3, :3]; Rd = R1 @ R0.T; ang = math.degrees(math.acos(max(-1, min(1, (np.trace(Rd) - 1) / 2))))
        hd = float(np.linalg.norm(B1[bn][:3, 3] - B0[bn][:3, 3]))
        rd[bn] = (round(ang, 1), round(hd, 3))
    rep["bone_rot_deg_and_head_shift"] = rd
    print("AUD", json.dumps(rep))
# hips
for c in ("waist.001", "waist"):
    nudge(c, "loc", 2, 0.3); nudge(c, "rot", 0, 0.4)
# foot and toe
for c in ("foot.L", "heelroll.L", "toeroll.L", "footcontrol.L", "Toe.L", "Bone.013"):
    for ax in (0, 1, 2): nudge(c, "rot", ax, 0.4)
# now with the IK switches ON (influence 1)
for sw in ("Bone", "Bone.008"):
    P[sw].location = (1.0, 0, 0)
upd(); M0 = evalmesh(); B0 = evalbones()
print("AUD ---- IK ON (Bone and Bone.008 x = 1)")
for c in ("lap.L", "leg.L", "foot.L", "arm.L", "forearm.L", "footcontrol.L", "IKfoot.L", "kneetarget.L", "handIK.L", "elbow.L"):
    for kind in ("rot", "loc"):
        for ax in (0, 1, 2): nudge(c, kind, ax, 0.4 if kind == "rot" else 0.1)
for sw in ("Bone", "Bone.008"): P[sw].location = (0, 0, 0)
upd()
