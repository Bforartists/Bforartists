"""review v5.7 B7: holders / bake / ranges on a library-overridden armature. The plain rig copy is saved as a library file in this run's temp folder, a new empty file links its collection and makes a
library override of it (headless), then the tool runs on the override. bforartists -b <plain copy> --python b_override.py -- <code> plain <out> <tag>"""
import sys, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
TMP = os.environ.get("TEMP"); lib = os.path.join(TMP, "lib_plain.blend"); res = dict(steps=[])
arm0 = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; cname = [c.name for c in bpy.data.collections if arm0.name in c.objects][0] if any(arm0.name in c.objects for c in bpy.data.collections) else None
if cname is None:          # the plain file keeps its objects in the scene collection: put them into a collection that can be linked
    cc = bpy.data.collections.new("CHAR"); bpy.context.scene.collection.children.link(cc)
    for o in list(bpy.context.scene.collection.objects): cc.objects.link(o); bpy.context.scene.collection.objects.unlink(o)
    cname = "CHAR"
res["source_collection"] = cname
bpy.ops.wm.save_as_mainfile(filepath=lib, copy=True)
bpy.ops.wm.read_homefile(use_empty=True)
with bpy.data.libraries.load(lib, link=True) as (src, dst): dst.collections = [cname]
coll = dst.collections[0]; sc = bpy.context.scene
inst = bpy.data.objects.new("inst", None); inst.instance_type = 'COLLECTION'; inst.instance_collection = coll; sc.collection.objects.link(inst)
try:
    ov = coll.override_hierarchy_create(sc, bpy.context.view_layer, reference=inst, do_fully_editable=True); res["override"] = ov.name
except Exception as e: res["override_error"] = repr(e)
try: bpy.data.objects.remove(inst)
except Exception: pass
arms = [(o.name, bool(o.library), bool(o.override_library)) for o in bpy.data.objects if o.type == 'ARMATURE']; res["armatures"] = arms
ovarm = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library is not None][0]
bpy.context.view_layer.objects.active = ovarm
try: bpy.ops.object.mode_set(mode='POSE')
except Exception as e: res["pose_mode_error"] = repr(e)
fp = os.path.join(TMP, "shot.blend"); bpy.ops.wm.save_as_mainfile(filepath=fp)
import b_common as B
from b_common import G
import r5
try:
    B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
    res["core_bound_to"] = dict(name=R.ob.name, library=bool(R.ob.library), override=bool(R.ob.override_library))
    body = CT["body"]; B.reset(); B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1)
    B.pin_range(J["foot_L"], 3, 20); B.autokey(False); res["tracks"] = B.tracks_plain(); res["pin_keys"] = V57.keys_of(R.ob, J["foot_L"])
    pl = R.to_world(np.array(C.tracks[J["foot_L"]][0]["loc"]))
    rep = V57.hold_pins(C, "HOLDERS"); res["holders_method"] = {k: v for k, v in rep["per_joint"].items()}
    rep = V57.hold_pins(C, "AUTO"); res["auto_method"] = {k: v for k, v in rep["per_joint"].items()}
    P = B.series(range(3, 21)); res["auto_slide_mm"] = round(max(B.mm(P[f][S.idx[J["foot_L"]]], pl) for f in P), 3)
    V57.remove_baked(C); P = B.series(range(3, 21)); res["after_remove_slide_mm"] = round(max(B.mm(P[f][S.idx[J["foot_L"]]], pl) for f in P), 1)
except Exception: res["error"] = traceback.format_exc()[-1500:]
print(TAG, json.dumps(res, default=str)); json.dump(res, open(os.path.join(OUT, "b_override.json"), "w"), indent=1, default=str)
