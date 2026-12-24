"""Builds and poses (a) one flat character limb by limb, (b) one real character with five limbs in one Build; saves each with its matrices."""
import sys, os, json
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(H))
sys.path.insert(0, os.path.join(W, "tests"))
_H = H
from flib import *
H = _H          # the helper has an H of its own (the tests folder)
import math
register(); O = os.path.join(H, "out", "plain"); os.makedirs(O, exist_ok=True); D = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine"); N = Vector((0, -1, 0))
def answer():
    for k in range(len(A.ADJ["parts"])):
        FU.select(k); m = A.ADJ["parts"][k]["model"]
        for j in list(FU.pending()): FC.click_joint(m, j, np.array(m["joints"][j])); FU.update_part()
def pose_save(name):
    n = 0
    for rig in [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']:
        set_ik(rig, 1.0)
        for k, pb in enumerate(rig.pose.bones):
            if any(c.is_visible_effectively for c in pb.bone.collections):
                pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0.1 * math.sin(k), 0.05, 0.12 * math.cos(k)); pb.location = (0.01 * math.sin(3 * k), 0, 0.01); n += 1
    bpy.context.view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(O, name + ".blend"), copy=False, compress=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(O, name + ".blend")); json.dump(mats(), open(os.path.join(O, name + ".json"), "w")); print("RES saved", name, "posed controls", n, "matrices", len(mats()))
def mats():
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in bpy.context.scene.objects:
        out["ob " + o.name] = [x for r in o.evaluated_get(dg).matrix_world for x in r]
        if o.type == 'ARMATURE':
            for pb in o.evaluated_get(dg).pose.bones: out["%s|%s" % (o.name, pb.name)] = [x for r in pb.matrix for x in r]
    return out
def drops(points):
    n = 0
    for limb, p in points:
        d = defn(D[limb[:3] if limb != "spine" else "spine"]); st = state(d, limb[:3] if limb != "spine" else "spine", Vector((p.x, 0, p.z)) + N * 20, -N)
        if st.get("flat") is None: print("RES refused", limb, st.get("flat_refused")); continue
        A.begin_drop(bpy.context, st, d); n += 1
    print("RES limbs in the session", n, [p["label"] for p in A.ADJ["parts"]]); answer(); A.ADJ["replace_parents"] = True; A.apply_session(bpy.context); A.end_session(bpy.context)
def mid(ob): return sum((ob.matrix_world @ Vector(c) for c in ob.bound_box), Vector()) / 8
T = open_case("simple", "flat_image_bent"); J = {k: [Vector(v) for v in js.values()] for k, js in T["joints"].items()}
for l in J: drops([(l, J[l][0].lerp(J[l][1], .6))])
pose_save("single_drops")
CH = os.path.join(os.path.dirname(W), "shared_input", "cc0_cutouts"); c = json.load(open(os.path.join(CH, "SPLIT.json")))["tune"][0]
open_blend(os.path.join(CH, "characters", c, c + ".blend")); T = json.load(open(os.path.join(CH, "characters", c, c + ".json")))
drops([(l, Vector(list(s["joints"].values())[0]["co"]).lerp(Vector(list(s["joints"].values())[1]["co"]), .6)) for l, s in T["limbs"].items()] + [("spine", mid(bpy.data.objects["trunk"]))])
for im in bpy.data.images:
    if im.filepath: im.filepath = bpy.path.abspath(im.filepath)
pose_save("several_drops")
