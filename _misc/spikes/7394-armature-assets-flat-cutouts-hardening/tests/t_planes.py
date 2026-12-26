# SPDX-License-Identifier: GPL-2.0-or-later
"""The built armature in the character's plane: how far the deform joints stand from one plane, the angle between the plane normal and the bend axis (bone X or Z),
the IK pole's offset from the plane, and what posing by the IK control does out of the plane."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
FU = sys.modules["bfa_rigging.flat_ui"]
out = []
for folder, case in (("simple", "flat_image"), ("new", "side_walk"), ("hard", "tilt_x30"), ("new", "tilted_parented"), ("new", "quadruped")):
    T = open_case(folder, case)
    for limb in [l for l in ("arm.L", "leg.L", "leg.FL", "leg.HL") if l in T["joints"]]:
        kind = limb[:3]
        names = list(T["joints"][limb])
        d = defn("Part Arm" if kind == "arm" else "Part Leg")
        p = Vector(T["joints"][limb][names[0]]).lerp(Vector(T["joints"][limb][names[1]]), 0.6)
        st = state(d, kind, *ray(p, T["normal"], T))
        n = Vector(st["flat"]["F"].n)
        rep, rig = build(st, d)
        coll = rig.data.collections_all[rep["part_collection"]]
        own = json.loads(coll["bfa_rigging_bones"])
        MW = rig.matrix_world
        heads = [MW @ rig.data.bones[b].head_local for b in own if rig.data.bones[b].use_deform]
        off = [h.dot(n) for h in heads]
        ang = []
        for b in own:
            bone = rig.data.bones[b]
            if bone.use_deform:
                M = (MW @ bone.matrix_local).to_3x3().normalized()
                ang.append(min(math.degrees(M.col[i].angle(n)) % 180 for i in (0, 2)))
                ang[-1] = min(ang[-1], 180 - ang[-1])
        poles = []
        for pb in rig.pose.bones:
            if pb.name in own:
                for c in pb.constraints:
                    if c.type == 'IK' and c.pole_target:
                        h = MW @ rig.pose.bones[c.pole_subtarget].head if c.pole_subtarget else c.pole_target.matrix_world.translation
                        poles.append(abs(h.dot(n) - float(np.mean(off))))
        set_ik(rig, 1.0)
        rest = points()
        ctrl = next((pb for pb in rig.pose.bones if pb.name in own and pb.name.startswith(("ik_hand.", "ik_foot."))), None)
        out_of_plane = in_plane = None
        if ctrl:
            u = n.orthogonal().normalized(); v = n.cross(u)
            h = MW @ ctrl.head
            worst_o = worst_i = 0.0
            for mv in (u * 0.12, -u * 0.12, v * 0.12, -v * 0.12):
                ctrl.matrix = MW.inverted() @ Matrix.Translation(mv * T["size"]) @ MW @ ctrl.matrix
                bpy.context.view_layer.update()
                now = points()
                for k in rest:
                    if len(now[k]) == len(rest[k]):
                        dv = now[k] - rest[k]
                        worst_o = max(worst_o, float(np.abs(dv @ np.array(n)).max()))
                        worst_i = max(worst_i, float(np.linalg.norm(dv, axis=1).max()))
                ctrl.matrix_basis = Matrix()
                bpy.context.view_layer.update()
            out_of_plane, in_plane = worst_o / T["size"] * 1000, worst_i / T["size"] * 1000
        r = dict(case=case, limb=limb, joints_off_one_plane_mm=round((max(off) - min(off)) * 1000 / T["size"], 3), bend_axis_off_normal_deg=round(max(ang), 3),
                 pole_off_plane_mm=round(max(poles) * 1000 / T["size"], 3) if poles else None, ik_out_of_plane_mm=out_of_plane and round(out_of_plane, 3), ik_in_plane_mm=in_plane and round(in_plane))
        out.append(r)
        print("RES", json.dumps(r), flush=True)
dump("t_planes.json", out)
