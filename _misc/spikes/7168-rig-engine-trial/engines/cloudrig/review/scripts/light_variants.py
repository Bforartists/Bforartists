"""Lightest rig CloudRig can make through its own component options. Steps are applied cumulatively to the
metarig, Generate is pressed after each, and size / hops / rest / a basic motion check are recorded.

  run.sh <file id> light_variants.py <leg|biped> <out.json>
"""
import bpy, sys, os, math
from mathutils import Quaternion, Vector
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C

KIND, OUT = C.args()[0], C.args()[1]
C.enable_addon()
meta = C.find_meta()
MP = meta.pose.bones
LIMBS = [n for n in ("Thigh.L", "Thigh.R", "UpperArm.L", "UpperArm.R") if n in MP and MP[n].cloudrig_component.component_type.startswith("Limb")]
CHAINS = [pb.name for pb in MP if pb.cloudrig_component.component_type and pb.cloudrig_component.component_type not in ("Raw Copy", "Single Control")]


def comp(n):
    return MP[n].cloudrig_component


def set_all(attr_path, value, names):
    for n in names:
        obj = comp(n).params
        parts = attr_path.split(".")
        for p in parts[:-1]:
            obj = getattr(obj, p)
        if hasattr(obj, parts[-1]):
            setattr(obj, parts[-1], value)


def gen_bbone0():
    g = meta.cloudrig.generator
    g.use_global_bbone_density = True; g.global_bbone_density = 0


STEPS = [
    ("as_file", lambda: None),
    ("stretch_segments_1", lambda: set_all("chain.segments", 1, CHAINS)),
    ("bbone_density_0 (no bendy segments)", gen_bbone0),
    ("parent_switching_off", lambda: set_all("parenting.parent_switching", False, CHAINS)),
    ("fk_hinge_off_and_no_fk_root", lambda: (set_all("fk_chain.hinge", False, CHAINS), set_all("fk_chain.root", False, CHAINS))),
    ("foot_roll_off", lambda: set_all("leg.use_foot_roll", False, LIMBS)),
    ("single_axis_joint_off", lambda: set_all("limb.limit_elbow_axes", False, LIMBS)),
    ("no_ik_pole", lambda: set_all("ik_chain.use_pole", False, LIMBS)),
]
if KIND == "biped":
    def spine_simple():
        if "Hips" in MP:
            comp("Hips").component_type = "Spine: Simple"
    STEPS.insert(6, ("spine_cartoon_to_simple", spine_simple))


def rest_check(R):
    P = R.pose.bones
    for pb in P:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()
    t = r = 0.0; worst = None
    for pb in P:
        if not pb.bone.use_deform:
            continue
        A = pb.matrix; B = pb.bone.matrix_local
        d = (A.translation - B.translation).length * 1000
        q = A.to_quaternion().rotation_difference(B.to_quaternion()).angle; q = math.degrees(min(q, 2 * math.pi - q))
        if d > t or q > r:
            worst = pb.name
        t = max(t, d); r = max(r, q)
    return {"deform_rest_max_mm": round(t, 4), "deform_rest_max_deg": round(r, 3), "worst": worst}


def motion_check(R):
    """IK leg: foot control up 0.15 m and pitch 25 deg; does the ankle follow the control, does the knee stay on the pole plane."""
    P = R.pose.bones; out = {}
    if "IK-Foot.L" not in P:
        return {"ik_foot": "missing"}
    props = P.get("Properties")
    for k in (props.keys() if props else []):
        if k.startswith("ik_") and "leg" in k and not k.startswith(("ik_pole", "ik_stretch", "ik_parents")):
            props[k] = 1.0
    c = P["IK-Foot.L"]
    c.location = (0, 0, 0.15)
    c.rotation_mode = c.rotation_mode
    if c.rotation_mode == 'QUATERNION':
        c.rotation_quaternion = Quaternion((1, 0, 0), math.radians(25))
    else:
        c.rotation_euler = (math.radians(25), 0, 0)
    R.update_tag(); bpy.context.view_layer.update()
    defs = [n for n in P.keys() if n.startswith("DEF-") and n.endswith(".L")]
    foot = next((n for n in defs if n.startswith("DEF-Foot")), None)
    if foot:
        out["ankle_to_ik_control_mm"] = round((P[foot].head - P["IK-Foot.L"].head).length * 1000, 3)
        out["ankle_rest_to_control_rest_mm"] = round((R.data.bones[foot].head_local - R.data.bones["IK-Foot.L"].head_local).length * 1000, 3)
        moved = (P[foot].head - R.data.bones[foot].head_local).length * 1000
        out["ankle_moved_mm"] = round(moved, 2)
        q = P[foot].matrix.to_quaternion().rotation_difference(R.data.bones[foot].matrix_local.to_quaternion()).angle
        out["foot_turned_deg"] = round(math.degrees(min(q, 2 * math.pi - q)), 2)
    c.location = (0, 0, 0); c.rotation_quaternion = (1, 0, 0, 0); c.rotation_euler = (0, 0, 0)
    R.update_tag(); bpy.context.view_layer.update()
    return out


def controls(R):
    vis = [c for c in R.data.collections_all if c.is_visible]
    return sorted({b.name for c in vis for b in c.bones if not b.use_deform and not b.name.startswith(("MCH", "ORG"))})


res = {"kind": KIND, "limbs": LIMBS, "chains": CHAINS, "steps": []}
for name, fn in STEPS:
    fn()
    r, ms = C.press_generate(meta)
    R = C.find_rig()
    sz = C.size_report(R)
    dp = C.depth_report(R)
    row = {"step": name, "result": str(r), "ms": round(ms, 1),
           "size": {k: sz[k] for k in ("bones", "deform", "bendy_deform", "constraints", "drivers", "drivers_reading_bone_transform", "drivers_reading_props_only")},
           "constraint_types": sz["constraint_types"], "driver_targets": sz["driver_targets"],
           "hops_max": dp["max"], "hops_median": dp["median"], "deform_over4": dp["over4"], "n_deform": dp["n_deform"], "hist": dp["hist"],
           "deepest_path": " ".join(dp["deepest_path"]),
           "warnings": sorted({l.description_short for l in meta.cloudrig.generator.logs}),
           "warning_details": [(l.description_short, l.base_bone_name, l.description[:160]) for l in meta.cloudrig.generator.logs
                               if l.description_short not in ("Unused Bone Collection", "Bad Bone Colors")],
           "rest": rest_check(R), "motion": motion_check(R),
           "properties": sorted(R.pose.bones["Properties"].keys()) if "Properties" in R.pose.bones else [],
           "deform_names": C.deform_names(R)}
    # control count: bones in collections visible in the generated rig
    row["visible_bones"] = len(controls(R))
    res["steps"].append(row)
    fp = os.path.join(C.REVIEW, "tmp", "light_%s_%d.blend" % (KIND, len(res["steps"]) - 1))
    for pb in R.pose.bones:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
    row["saved"] = fp
    print("STEP", name, row["size"]["bones"], row["size"]["constraints"], row["size"]["drivers"], "hops", row["hops_max"], row["hops_median"], row["rest"], row["motion"])
C.dump(res, OUT)
