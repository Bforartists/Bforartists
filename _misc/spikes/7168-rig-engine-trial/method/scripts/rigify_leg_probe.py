"""Same checks as own_probe.py sections 2/6/7 on the Rigify leg (rigify__leg_single.blend), IK mode, pole on.
  bforartists -b --factory-startup rigify__leg_single.blend --python rigify_leg_probe.py -- <out.json>
"""
import bpy, sys, json, math
from mathutils import Vector, Quaternion

OUT = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["RIG LEG Single"]
pb = rig.pose.bones
vl = bpy.context.view_layer
pb["thigh_parent.L"]["pole_vector"] = True
rig.update_tag()
res = {"IK_Stretch_default": pb["thigh_parent.L"].get("IK_Stretch"), "IK_FK": pb["thigh_parent.L"].get("IK_FK")}


def reset():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)


def wpt(v):
    return rig.matrix_world @ v


def rot(p, ax, deg):
    v = [0, 0, 0]; v[ax] = 1
    if p.rotation_mode == 'QUATERNION':
        p.rotation_quaternion = Quaternion(v, math.radians(deg))
    else:
        e = [0, 0, 0]; e[ax] = math.radians(deg); p.rotation_euler = e


def knee_off():
    hip = wpt(pb["ORG-thigh.L"].head); knee = wpt(pb["ORG-shin.L"].head); ankle = wpt(pb["ORG-shin.L"].tail)
    pole = wpt(pb["thigh_ik_target.L"].head)
    n = (ankle - hip).cross(pole - hip).normalized()
    return round(abs((knee - hip).dot(n)) * 1000, 2)


def set_world_offset(name, off):
    b = rig.data.bones[name]
    pb[name].location = (rig.matrix_world.to_3x3() @ b.matrix_local.to_3x3()).inverted() @ Vector(off)


reach = {}
for nm, loc, r in (("up_0.15", (0, 0, 0.15), None), ("side_0.10", (0.10, 0, 0.10), None),
                   ("up0.1_yaw30", (0, 0, 0.10), ("Z", 30)), ("up0.1_roll20", (0, 0, 0.10), ("Y", 20)),
                   ("up0.1_pitch25", (0, 0, 0.10), ("X", 25))):
    reset()
    set_world_offset("foot_ik.L", loc)
    if r:
        # rotate about the world axis, expressed in the control's local frame
        b = rig.data.bones["foot_ik.L"]
        wax = Vector({"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[r[0]])
        lax = (b.matrix_local.to_3x3().inverted() @ wax).normalized()
        pb["foot_ik.L"].rotation_quaternion = Quaternion(lax, math.radians(r[1]))
    vl.update()
    reach[nm] = {"knee_off_pole_plane_mm": knee_off(),
                 "thigh_scale_y": round(pb["ORG-thigh.L"].matrix.to_scale().y, 4),
                 "shin_scale_y": round(pb["ORG-shin.L"].matrix.to_scale().y, 4),
                 "ankle_to_foot_ik_mm": round((wpt(pb["ORG-shin.L"].tail) - wpt(pb["foot_ik.L"].head)).length * 1000, 1)}
res["reach"] = reach
# beyond reach
for nm, loc in (("beyond_down_0.10", (0, 0, -0.10)),):
    reset(); set_world_offset("foot_ik.L", loc); vl.update()
    res[nm] = {"thigh_scale_y": round(pb["ORG-thigh.L"].matrix.to_scale().y, 4),
               "ankle_to_target_mm": round((wpt(pb["ORG-shin.L"].tail) - wpt(pb["MCH-thigh_ik_target.L"].head)).length * 1000, 1)}
# foot roll: Rigify rolls with foot_heel_ik.L rotation about X
roll = {}
for deg in (30, -30, 60):
    reset()
    rot(pb["foot_heel_ik.L"], 0, deg)
    vl.update()
    roll[str(deg)] = {"ankle_z_mm": round(wpt(pb["ORG-shin.L"].tail).z * 1000, 1),
                      "toe_tip_z_mm": round(wpt(pb["DEF-toe.L"].tail).z * 1000, 1),
                      "ball_z_mm": round(wpt(pb["DEF-toe.L"].head).z * 1000, 1)}
reset(); vl.update()
roll["rest"] = {"ankle_z_mm": round(wpt(pb["ORG-shin.L"].tail).z * 1000, 1),
                "toe_tip_z_mm": round(wpt(pb["DEF-toe.L"].tail).z * 1000, 1)}
res["foot_roll_foot_heel_ik"] = roll
json.dump(res, open(OUT, "w"), indent=1)
print("RIGIFY LEG", json.dumps(res))
