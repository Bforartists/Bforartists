# Chain rig (leg_single) rebuild with the add-on's own generators (rgc.generatorsbones Ik / Fk), add-on registered.
# case: again | wrap | wrap_edit | wrap_rename | wrap_add      args: <config.json> <out.json> <case>
import bpy, sys, json, math
from mathutils import Quaternion, Vector
cfg_path, out_path, case = sys.argv[sys.argv.index("--") + 1:][:3]
ns = {}
exec(compile(open("<setup notes>/rc_setup.py").read(), "rc_setup", "exec"), ns)   # the test file's helpers _gen, _attach
cfg = json.load(open(cfg_path)); var = next(v for v in cfg["variants"] if v["name"] == "ik")
rig = bpy.data.objects[cfg["armature"]]; vl = bpy.context.view_layer; sc = bpy.context.scene
AX = {"X": 0, "Y": 1, "Z": 2}; FR = (1, 11, 21)
def key_pose():
    for f in FR:
        k = (f - 1) / 20.0; sc.frame_set(f)
        for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
        for c in var["controls"]:
            pb = rig.pose.bones[c["bone"]]; ax = AX[c["axis"]]
            if c["channel"] == "location":
                l = list(pb.location); l[ax] += c["amount"] * k; pb.location = l
            else:
                v = [0, 0, 0]; v[ax] = 1; a = math.radians(c["amount"]) * k
                if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion(v, a)
                else:
                    e = list(pb.rotation_euler); e[ax] += a; pb.rotation_euler = e
        for c in var["controls"]:
            pb = rig.pose.bones[c["bone"]]
            pb.keyframe_insert("location", frame=f); pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler", frame=f)
def fcurves():
    act = rig.animation_data.action
    if hasattr(act, "fcurves"): return list(act.fcurves)
    return [fc for l in act.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
def resolving():
    n = ok = 0
    for fc in fcurves():
        n += 1
        try: rig.path_resolve(fc.data_path); ok += 1
        except Exception: pass
    return ok, n
def deform(rename=None):
    r = {}
    for f in FR:
        sc.frame_set(f); vl.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        r[f] = {(rename or {}).get(b.name, b.name): (ev.matrix_world @ ev.pose.bones[b.name].matrix).copy() for b in rig.data.bones if b.use_deform}
    return r
def dd(a, b):
    mm = deg = 0; miss = 0
    for f in FR:
        for n in a[f]:
            if n not in b[f]: miss += 1; continue
            mm = max(mm, (a[f][n].translation - b[f][n].translation).length * 1000)
            ang = math.degrees(a[f][n].to_quaternion().rotation_difference(b[f][n].to_quaternion()).angle); deg = max(deg, min(ang, 360 - ang))
    return round(mm, 3), round(deg, 3), miss
def mesh21():
    sc.frame_set(21); dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in bpy.data.objects:
        if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers):
            e = o.evaluated_get(dg); me = e.to_mesh(); out += [v.co.copy() for v in me.vertices]; e.to_mesh_clear()
    return out
def edit():
    if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    for o in vl.objects: o.select_set(False)
    rig.select_set(True); vl.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); return rig.data.edit_bones
def generate(ik, fk):
    new = []
    for kind, ch in (("Ik", ik), ("Fk", fk)):
        n = ns["_gen"](rig, ch, kind); ns["_attach"](rig, ch[0], n); new += n
    return new
def clean():
    """what a wrapper of ours would do: delete every generated (non-deform) bone and the constraints on deform bones"""
    eb = edit()
    for b in [b for b in eb if not b.use_deform]: eb.remove(b)
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in rig.pose.bones:
        for c in list(pb.constraints): pb.constraints.remove(c)
res = {"case": case}
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
sc.frame_start = 1; sc.frame_end = 21
key_pose(); m0 = deform(); v0 = mesh21(); names0 = sorted(b.name for b in rig.data.bones)
res["before"] = {"bones": len(names0), "fcurves_resolving": resolving()}
IK = ["thigh.L", "shin.L", "foot.L"]; FK = ["toe.L"]; ren = None
if case == "again":
    res["new_bones"] = generate(IK, FK)
else:
    clean()
    if case == "wrap_edit":
        eb = edit(); b = eb["thigh.L"]; d = (b.tail - b.head) * 0.1
        for c in b.children_recursive:
            if not c.use_connect: c.head = c.head + d
            c.tail = c.tail + d
        b.tail = b.tail + d; bpy.ops.object.mode_set(mode='OBJECT')
    if case == "wrap_rename":
        rig.data.bones["thigh.L"].name = "upperleg.L"; IK = ["upperleg.L", "shin.L", "foot.L"]; ren = {"upperleg.L": "thigh.L"}
    if case == "wrap_add":
        eb = edit(); t = eb["toe.L"]; nb = eb.new("toe_end.L"); nb.head = t.tail; nb.tail = t.tail + (t.tail - t.head) * 0.5
        nb.parent = t; nb.use_connect = True; nb.use_deform = True; nb.roll = t.roll; bpy.ops.object.mode_set(mode='OBJECT')
        FK = ["toe.L", "toe_end.L"]
    res["new_bones"] = generate(IK, FK)
names1 = sorted(b.name for b in rig.data.bones)
res["after"] = {"bones": len(names1), "same_names": names1 == names0, "added": sorted(set(names1) - set(names0)), "removed": sorted(set(names0) - set(names1)),
                "fcurves_resolving": resolving(), "action_assigned": rig.animation_data.action is not None}
res["deform_vs_before_mm_deg_missing"] = dd(m0, deform(ren))
v1 = mesh21(); res["mesh_frame21_vs_before_mm"] = round(max((a - b).length for a, b in zip(v0, v1)) * 1000, 3) if len(v0) == len(v1) else "vertex count changed"
if case == "wrap_rename":
    # a wrapper could remap the curves by the generator's naming rule (controls are named after the first chain bone)
    for fc in fcurves(): fc.data_path = fc.data_path.replace('"cont_ik_thigh.L', '"cont_ik_upperleg.L').replace('"ik_thigh.L', '"ik_upperleg.L')
    res["after_remap"] = {"fcurves_resolving": resolving(), "deform_vs_before_mm_deg_missing": dd(m0, deform(ren))}
json.dump(res, open(out_path, "w"), indent=1, default=str)
print("RES", json.dumps(res, default=str))
