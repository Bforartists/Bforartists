# Template rebuild = Reset Armature (rgc.rstarmature RESET_ALL), add-on registered.
# 1) key the IK pose at frames 1/11/21 with switches keyed; 2) press; 3) list every constraint value that changed,
# split into driven and not driven; 4) wrapper: restore the non-driven values after the press; 5) 10 % edit + wrapper.
# args: <config_on.json> <out.json>
import bpy, sys, json, math
from mathutils import Quaternion, Vector
cfg_path, out_path = sys.argv[sys.argv.index("--") + 1:][:2]
cfg = json.load(open(cfg_path)); V = {v["name"]: v for v in cfg["variants"]}
rig = bpy.data.objects[cfg["armature"]]; vl = bpy.context.view_layer; sc = bpy.context.scene
G = rig.RGC_Armature_GrupsProps[0]
def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                return dict(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'), space_data=a.spaces.active)
    return {}
def select_rig():
    if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    for o in vl.objects: o.select_set(False)
    rig.select_set(True); vl.objects.active = rig
def press():
    select_rig()
    with bpy.context.temp_override(**v3d()): r = bpy.ops.rgc.rstarmature(type="RESET_ALL")
    if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    return list(r)
AX = {"X": 0, "Y": 1, "Z": 2}
FR = (1, 11, 21)
def key_pose():
    sw = [s["path"].split(".")[-1] for s in V["ik"]["set"]]
    for f in FR:
        k = (f - 1) / 20.0; sc.frame_set(f)
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0)
        for c in V["ik"]["controls"]:
            pb = rig.pose.bones[c["bone"]]; ax = AX[c["axis"]]
            if c["channel"] == "location":
                l = list(pb.location); l[ax] += c["amount"] * k; pb.location = l
            else:
                v = [0, 0, 0]; v[ax] = 1; a = math.radians(c["amount"]) * k
                if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion(v, a)
                else:
                    e = list(pb.rotation_euler); e[ax] += a; pb.rotation_euler = e
        for c in V["ik"]["controls"]:
            pb = rig.pose.bones[c["bone"]]
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler", frame=f)
        for s in sw:
            rig.keyframe_insert('RGC_Armature_GrupsProps[0].%s' % s, frame=f)
def deform():
    names = [b.name for b in rig.data.bones if b.use_deform]; r = {}
    for f in FR:
        sc.frame_set(f); vl.update(); ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        r[f] = {n: (ev.matrix_world @ ev.pose.bones[n].matrix).copy() for n in names}
    return r
def dd(a, b):
    mm = 0; deg = 0; worst = None
    for f in FR:
        for n in a[f]:
            d = (a[f][n].translation - b[f][n].translation).length * 1000
            if d > mm: mm, worst = d, (f, n)
            deg = max(deg, math.degrees(a[f][n].to_quaternion().rotation_difference(b[f][n].to_quaternion()).angle))
    return round(mm, 3), round(deg, 3), worst
SKIP = {"rna_type", "name", "type", "is_valid", "is_override_data_local", "error_location", "error_rotation", "show_expanded", "active"}
def cons_snapshot():
    s = {}
    for pb in rig.pose.bones:
        for c in pb.constraints:
            base = 'pose.bones["%s"].constraints["%s"]' % (pb.name, c.name)
            for p in c.bl_rna.properties:
                if p.identifier in SKIP or p.type in ('POINTER', 'COLLECTION'): continue
                v = getattr(c, p.identifier)
                try: v = tuple(v)
                except TypeError: pass
                s[base + "." + p.identifier] = v
            if c.type == 'ARMATURE':
                for i, t in enumerate(c.targets): s[base + ".targets[%d].weight" % i] = t.weight
    return s
def set_path(path, v):
    head, prop = path.rsplit(".", 1)
    obj = rig.path_resolve(head)
    setattr(obj, prop, v)
driven = {fc.data_path for fc in rig.animation_data.drivers}
res = {}
select_rig(); sc.frame_start = 1; sc.frame_end = 21
key_pose()
m0 = deform(); c0 = cons_snapshot()
res["press1"] = press()
m1 = deform(); c1 = cons_snapshot()
changed = [k for k in c0 if c0[k] != c1.get(k)]
res["changed_total"] = len(changed)
res["changed_driven"] = sum(1 for k in changed if k in driven)
nd = [k for k in changed if k not in driven]
res["changed_not_driven"] = len(nd)
from collections import Counter
res["changed_not_driven_by_property"] = Counter(k.rsplit(".", 1)[1] for k in nd).most_common()
res["changed_not_driven_examples"] = [(k, c0[k], c1[k]) for k in nd[:25]]
res["deform_after_press1_vs_before"] = dd(m0, m1)
# wrapper: restore every non-driven constraint value the press changed
for k in nd:
    try: set_path(k, c0[k])
    except Exception as e: res.setdefault("restore_errors", []).append((k, str(e)[:80]))
rig.update_tag(); m1w = deform()
res["deform_after_press1_plus_restore_vs_before"] = dd(m0, m1w)
# which single properties matter? restore by property family, one at a time, from the pressed state
fam = {}
for prop, _n in res["changed_not_driven_by_property"]:
    for k in nd: set_path(k, c1[k])            # back to the pressed state
    for k in nd:
        if k.endswith("." + prop): set_path(k, c0[k])
    rig.update_tag(); fam[prop] = dd(m0, deform())
res["restore_one_family_only"] = fam
for k in nd: set_path(k, c0[k])
rig.update_tag()
# second press: does it move again? and does the wrapper still hold?
res["press2"] = press(); m2 = deform(); c2 = cons_snapshot()
res["press2_changed_not_driven"] = sum(1 for k in c0 if c0[k] != c2.get(k) and k not in driven)
res["deform_after_press2_vs_before"] = dd(m0, m2)
for k in [k for k in c0 if c0[k] != c2.get(k) and k not in driven]: set_path(k, c0[k])
rig.update_tag(); res["deform_after_press2_plus_restore_vs_before"] = dd(m0, deform())
# 10 % edit of base_leg_L.001 (children follow), press, restore
select_rig(); bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones; b = eb["base_leg_L.001"]
d = (b.tail - b.head) * 0.1
kids = [c for c in b.children_recursive]
b.tail = b.tail + d
for c in kids:
    if not c.use_connect: c.head = c.head + d
    c.tail = c.tail + d
bpy.ops.object.mode_set(mode='OBJECT')
c_pre = cons_snapshot()
res["press_edit"] = press(); me = deform(); ce = cons_snapshot()
nd_e = [k for k in c_pre if c_pre[k] != ce.get(k) and k not in driven]
res["edit_changed_not_driven"] = len(nd_e)
res["deform_after_edit_vs_before"] = dd(m0, me)
for k in nd_e: set_path(k, c_pre[k])
rig.update_tag(); res["deform_after_edit_plus_restore_vs_before"] = dd(m0, deform())
res["action_assigned"] = bool(rig.animation_data and rig.animation_data.action)
json.dump(res, open(out_path, "w"), indent=1, default=str)
for k, v in res.items():
    if k not in ("changed_not_driven_examples",): print(k, v)
