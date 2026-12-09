# Evaluate the Rig Creator human template in one of four modes and dump deform-bone world matrices per pose.
#   off     : add-on not registered, file as is
#   addon   : real add-on registered at start (run with --addons ...)
#   standin : own PropertyGroup named RGC_Armature_GrupsProps registered (no add-on code), file reopened
#   rawpath : no class; driver variable paths rewritten in memory to raw ID-property paths
# args: <mode> <config_on.json> <out.json>
import bpy, sys, json, math
from mathutils import Quaternion, Vector
mode, cfg_path, out_path = sys.argv[sys.argv.index("--") + 1:][:3]
cfg = json.load(open(cfg_path))
G = "RGC_Armature_GrupsProps"

def rig_obj():
    return bpy.data.objects[cfg["armature"]]

if mode == "standin":
    stored = rig_obj()[G][0].to_dict()
    ann = {}
    for k, v in stored.items():
        ann[k] = bpy.props.FloatProperty(default=0.0) if isinstance(v, float) else bpy.props.IntProperty(default=0)
    SG = type("RGC_Armature_GrupsProps", (bpy.types.PropertyGroup,), {"__annotations__": ann})
    bpy.utils.register_class(SG)
    bpy.types.Object.RGC_Armature_GrupsProps = bpy.props.CollectionProperty(type=SG)
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)

rig = rig_obj(); vl = bpy.context.view_layer
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
out = {"mode": mode, "group_registered": hasattr(bpy.types.Object, G)}

if mode == "rawpath":
    n = 0
    for fc in rig.animation_data.drivers:
        for v in fc.driver.variables:
            for t in v.targets:
                p = t.data_path or ""
                if p.startswith(G + "[0]."):
                    t.data_path = '["%s"][0]["%s"]' % (G, p[len(G) + 4:]); n += 1
    out["rewritten_paths"] = n
    rig.update_tag(); bpy.context.evaluated_depsgraph_get()
    bpy.context.view_layer.depsgraph.update()

registered = hasattr(bpy.types.Object, G)
grp_stored = rig[G][0].to_dict()

def setp(k, v):
    if registered:
        g = getattr(rig, G)[0]; p = g.bl_rna.properties[k]
        if p.type == 'BOOLEAN': setattr(g, k, bool(v))
        elif p.type == 'INT': setattr(g, k, int(v))
        elif p.type == 'FLOAT': setattr(g, k, float(v))
        elif p.type == 'ENUM':
            it = next((i.identifier for i in p.enum_items if i.value == int(v)), None)
            if it is not None: setattr(g, k, it)
    else:
        old = rig[G][0][k]
        rig[G][0][k] = float(v) if isinstance(old, float) else int(v)
    rig.update_tag(); vl.update()

# stored pose channels (10 bones carry non-rest values in the file)
base = {pb.name: (pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), pb.scale.copy()) for pb in rig.pose.bones}
def reset():
    for pb in rig.pose.bones:
        l, q, e, s = base[pb.name]; pb.location = l; pb.rotation_quaternion = q; pb.rotation_euler = e; pb.scale = s
    for k, v in grp_stored.items():
        cur = getattr(getattr(rig, G)[0], k) if registered else rig[G][0][k]
        if registered:
            p = getattr(rig, G)[0].bl_rna.properties[k]
            # the add-on keeps each enum in step with its int through update callbacks (enum value = int + 1);
            # the stored file has them out of step, so restoring the enum would rewrite the int: restore ints only
            if p.type == 'ENUM': continue
        if float(cur) != float(v): setp(k, v)
    rig.update_tag(); vl.update()

AX = {"X": 0, "Y": 1, "Z": 2}
def apply(c):
    pb = rig.pose.bones[c["bone"]]; ax = AX[c["axis"]]
    if c["channel"] == "location":
        l = list(pb.location); l[ax] += c["amount"]; pb.location = l
    else:
        v = [0, 0, 0]; v[ax] = 1; ang = math.radians(c["amount"])
        if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion(v, ang)
        elif pb.rotation_mode == 'AXIS_ANGLE': raise RuntimeError("axis angle")
        else:
            e = list(pb.rotation_euler); e[ax] += ang; pb.rotation_euler = e

def dmat():
    vl.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mw = ev.matrix_world
    return {b.name: [x for r in (mw @ ev.pose.bones[b.name].matrix) for x in r] for b in rig.data.bones if b.use_deform}

def ctrl_pos(names):
    vl.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return {n: list(ev.matrix_world @ ev.pose.bones[n].matrix.translation) for n in names if n in ev.pose.bones}

V = {v["name"]: v for v in cfg["variants"]}
poses = {}
def run(name, sets=(), controls=(), after=None):
    reset()
    for k, v in sets: setp(k, v)
    for c in controls: apply(c)
    if after: after()
    poses[name] = {"deform": dmat(), "ctrl": ctrl_pos(["ik_arm_L.003", "ik_arm_L.003.001", "ik_leg_L", "ik_leg_L.005", "polearm_L", "subeyes"])}

def cfg_sets(var):
    return [(s["path"].split(".")[-1], s["value"]) for s in var.get("set", [])]

run("rest")
run("ik", cfg_sets(V["ik"]), V["ik"]["controls"])
run("fk", cfg_sets(V["fk"]), V["fk"]["controls"])
body = [{"bone": "Root_hip", "channel": "location", "axis": "Z", "amount": 0.10},
        {"bone": "rot_spine_UP.002", "channel": "rotation", "axis": "X", "amount": 20},
        {"bone": "shoulder_L", "channel": "rotation", "axis": "Z", "amount": 15},
        {"bone": "shoulder_R", "channel": "rotation", "axis": "Z", "amount": -15}]
for k in range(5):
    run("arm_follow_%d" % k, [("arm_followed_L", k), ("arm_followed_R", k)], body)
legbody = [{"bone": "Root_hip", "channel": "location", "axis": "Z", "amount": 0.10},
           {"bone": "root_leg_L", "channel": "rotation", "axis": "X", "amount": 15}]
for k in range(3):
    run("leg_follow_%d" % k, [("leg_followed_L", k), ("leg_followed_R", k)], legbody)
headrot = [{"bone": "head", "channel": "rotation", "axis": "X", "amount": 20}, {"bone": "neck", "channel": "rotation", "axis": "X", "amount": 15}]
for k in (0, 1, 2):
    run("eyes_%d" % k, [("eyes", float(k))], headrot)
run("ik_pole_off", cfg_sets(V["ik"]) + [("arm_rot_L", 0), ("arm_rot_R", 0), ("leg_rot_L", 0), ("leg_rot_R", 0)], V["ik"]["controls"])
far = [{"bone": "ik_arm_L.003", "channel": "location", "axis": "Y", "amount": 0.5}, {"bone": "ik_leg_L", "channel": "location", "axis": "Y", "amount": 0.5}]
run("ik_far_stretch_on", cfg_sets(V["ik"]), far)
run("ik_far_stretch_off", cfg_sets(V["ik"]) + [("arm_stretch_to_L", 0), ("arm_stretch_to_R", 0), ("leg_stretch_to_L", 0), ("leg_stretch_to_R", 0)], far)
run("fingers_master_ik", [("fingers_fk_a_ik_L", 1.0)], [])
# pole-follow toggled after posing (the add-on's update callback runs here when registered)
def toggle(): setp("arm_pole_followed_L", 0); setp("leg_pole_followed_L", 0)
run("ik_pole_follow_toggled", cfg_sets(V["ik"]), V["ik"]["controls"], after=toggle)
out["poses"] = poses
out["group_after"] = rig[G][0].to_dict()
json.dump(out, open(out_path, "w"))
print("DONE", mode, len(poses))
