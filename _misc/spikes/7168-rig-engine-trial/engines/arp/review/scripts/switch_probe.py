"""IK/FK switch check: at each switch value, does moving the IK foot control move any deform bone of that leg,
and does an FK rotation move it?  -- <armature> <side suffix e.g. .l> <out.json>
Also reads the evaluated influences of the constraints on the leg result bones."""
import bpy, os, importlib.util, math
from mathutils import Vector, Euler, Quaternion
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); rig = bpy.data.objects[A[0]]; sd = A[1]
pb = rig.pose.bones
ikc = pb["c_foot_ik" + sd]
leg_def = [n for n in rv.deform_names(rig) if n.endswith(sd) and any(k in n for k in ("thigh", "leg", "foot", "toes"))
           and not n.startswith(("c_toes_", "toes_thumb", "toes_index", "toes_middle", "toes_ring", "toes_pinky"))]
vl = bpy.context.view_layer


def state():
    vl.update()
    return {k: v.copy() for k, v in rv.deform_world(rig, leg_def).items()}


def d(a, b):
    w = [0, 0]
    for k in a:
        t, r = rv.mat_diff(a[k], b[k]); w[0] = max(w[0], t); w[1] = max(w[1], r)
    return [round(w[0], 3), round(w[1], 3)]


def rot(bn, deg, axis=0):
    p = pb[bn]; e = [0, 0, 0]; e[axis] = math.radians(deg)
    if p.rotation_mode == 'QUATERNION':
        ax = Vector((0, 0, 0)); ax[axis] = 1; p.rotation_quaternion = Quaternion(ax, math.radians(deg))
    else:
        p.rotation_euler = Euler(e, p.rotation_mode)


res = {"leg_deform": leg_def, "rows": []}
for sw in (0.0, 0.5, 1.0):
    rv.reset_pose(rig)
    ikc["ik_fk_switch"] = sw
    base = state()
    ikc.location = (0, 0, 0.15)            # IK foot control moved 0.15 m along its local Z
    mv_ik = state()
    ikc.location = (0, 0, 0)
    rot("c_thigh_fk" + sd, 30, 2)
    mv_fk = state()
    rot("c_thigh_fk" + sd, 0, 2)
    infl = {}
    for n in ("thigh" + sd, "leg" + sd, "foot" + sd, "toes_01" + sd):
        if n in pb:
            infl[n] = [(c.name, c.type, round(c.influence, 3)) for c in pb[n].constraints]
    res["rows"].append({"switch": sw, "ik_control_moved__deform_change_mm_deg": d(base, mv_ik),
                        "fk_thigh_turned_30__deform_change_mm_deg": d(base, mv_fk), "influences_after_eval": infl})
# driver fcurve shape for the IK influence drivers of this leg
ad = rig.animation_data
res["ik_influence_drivers"] = []
for fc in ad.drivers:
    if ('"rotIK"' in fc.data_path or '"locIK"' in fc.data_path or '"ik_rot"' in fc.data_path) and sd in fc.data_path and "dupli" not in fc.data_path:
        res["ik_influence_drivers"].append({"path": fc.data_path, "expr": fc.driver.expression,
                                            "curve": [tuple(round(x, 3) for x in k.co) for k in fc.keyframe_points],
                                            "extrapolation": fc.extrapolation})
rv.dump(res, A[2])
for r in res["rows"]:
    print("SW", r["switch"], "ik move ->", r["ik_control_moved__deform_change_mm_deg"], " fk turn ->", r["fk_thigh_turned_30__deform_change_mm_deg"])
for x in res["ik_influence_drivers"]:
    print("DRV", x)
print("DONE")
