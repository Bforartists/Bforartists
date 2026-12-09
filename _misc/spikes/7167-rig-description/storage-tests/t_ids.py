# Review test: do bone ids stored as custom properties survive Edit Mode operations?
# Also: JSON string on armature data, data path string after rename, a 10 line reader.
import bpy, json, sys, os

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
res = {}

def fresh(name="T"):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for a in list(bpy.data.armatures):
        bpy.data.armatures.remove(a)
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for i, (n, h, t) in enumerate([("upper_arm.L", (0.2, 0, 1.4), (0.5, 0, 1.4)),
                                    ("forearm.L", (0.5, 0, 1.4), (0.8, 0, 1.4)),
                                    ("hand.L", (0.8, 0, 1.4), (0.9, 0, 1.4))]):
        eb = arm.edit_bones.new(n)
        eb.head, eb.tail = h, t
        if prev:
            eb.parent = prev
            eb.use_connect = True
        prev = eb
    bpy.ops.object.mode_set(mode='POSE')
    for i, b in enumerate(arm.bones):
        b["bfa_id"] = "b%04d" % (101 + i)          # Bone (armature data)
        ob.pose.bones[b.name]["bfa_id"] = "b%04d" % (101 + i)  # PoseBone (object)
    ob.pose.bones["upper_arm.L"]["ik"] = 1.0
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob, arm

def snap(ob, arm):
    return {b.name: {"bone": b.get("bfa_id"), "pose": ob.pose.bones[b.name].get("bfa_id")} for b in arm.bones}

def edit_op(fn, select=None):
    ob, arm = fresh()
    bpy.ops.object.mode_set(mode='EDIT')
    for eb in arm.edit_bones:
        s = (select is None) or (eb.name in select)
        eb.select = eb.select_head = eb.select_tail = s
    arm.edit_bones.active = arm.edit_bones[select[0] if select else "upper_arm.L"]
    err = None
    try:
        fn(arm)
    except Exception as e:
        err = repr(e)
    bpy.ops.object.mode_set(mode='OBJECT')
    return {"error": err, "bones": snap(ob, arm)}

res["baseline"] = snap(*fresh())
res["edit_roundtrip"] = edit_op(lambda a: None)
res["duplicate"] = edit_op(lambda a: bpy.ops.armature.duplicate(), ["forearm.L"])
res["subdivide"] = edit_op(lambda a: bpy.ops.armature.subdivide(number_cuts=1), ["forearm.L"])
res["symmetrize"] = edit_op(lambda a: bpy.ops.armature.symmetrize(direction='POSITIVE_X'))
res["extrude"] = edit_op(lambda a: bpy.ops.armature.extrude(forked=False), ["hand.L"])
def ren(a):
    a.edit_bones["forearm.L"].name = "lower_arm.L"
res["rename_in_edit"] = edit_op(ren)

# Data path string after a rename (draft: switch.path as a string)
ob, arm = fresh()
path = 'pose.bones["upper_arm.L"]["ik"]'
before = ob.path_resolve(path)
arm.bones["upper_arm.L"].name = "shoulder_fk.L"
try:
    after = ob.path_resolve(path)
except Exception as e:
    after = "FAILS: " + repr(e)
res["data_path_after_rename"] = {"path": path, "before": before, "after": after}

# JSON on armature data: write, save, reload, read with a 10 line reader
ob, arm = fresh()
desc = {"version": 1, "written_by": "test", "body_control": "b0101", "parts": [
    {"id": "arm.L", "kind": "limb", "joints": [
        {"id": "arm.L.shoulder", "read_bone": "b0101", "deform_bones": ["b0101"]},
        {"id": "arm.L.elbow", "read_bone": "b0102", "deform_bones": ["b0102"]},
        {"id": "arm.L.wrist", "read_bone": "b0103", "deform_bones": ["b0103"]}]}]}
arm["bfa_rig_description"] = json.dumps(desc)
big = json.dumps({"pad": "x" * 500000})
arm["big"] = big
fp = os.path.join(os.path.dirname(OUT), "t_ids_save.blend")
bpy.ops.wm.save_as_mainfile(filepath=fp)
bpy.ops.wm.open_mainfile(filepath=fp)
arm = bpy.data.armatures["T"]
res["json_reload_equal"] = json.loads(arm["bfa_rig_description"]) == desc
res["big_string_len_after_reload"] = len(arm["big"])
res["json_type"] = type(arm["bfa_rig_description"]).__name__

# 10 line reader (resolve ids to names)
reader_out = []
d = json.loads(arm["bfa_rig_description"])
names = {b["bfa_id"]: b.name for b in arm.bones if "bfa_id" in b}
for p in d["parts"]:
    reader_out.append(p["id"] + " " + p["kind"])
    for j in p["joints"]:
        reader_out.append("  %s read=%s deform=%s" % (j["id"], names.get(j["read_bone"], "?"), [names.get(x, "?") for x in j["deform_bones"]]))
res["reader_out"] = reader_out

# Typo robustness: one broken character
try:
    json.loads(arm["bfa_rig_description"][:-1])
    res["json_truncated"] = "parses"
except Exception as e:
    res["json_truncated"] = "whole description unreadable: " + type(e).__name__

os.remove(fp)
with open(OUT, "w") as f:
    json.dump(res, f, indent=1)
print("DONE")
