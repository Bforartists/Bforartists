import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r_common import *
key = args()[0]
info = open_char(key)
rig = find_rig(); meshes, children = deps_of(rig)
d = describe(rig, meshes, children); d.update(info)
d["scene_objects"] = len(bpy.context.scene.objects); d["all_objects"] = len(bpy.data.objects)
d["rig_has_action"] = bool(rig.animation_data and rig.animation_data.action)
dg = bpy.context.evaluated_depsgraph_get()
d["eval_verts_total"] = sum(len(o.evaluated_get(dg).data.vertices) for o in meshes if o.name in bpy.context.view_layer.objects)
# drivers anywhere reading the scene or 'frame'
drv = []
for idb in list(bpy.data.objects) + list(bpy.data.shape_keys) + list(bpy.data.armatures) + list(bpy.data.meshes):
    ad = getattr(idb, "animation_data", None)
    if not ad: continue
    for fc in ad.drivers:
        e = fc.driver.expression
        for v in fc.driver.variables:
            for t in v.targets:
                if t.id_type == 'SCENE' or (t.id and t.id.__class__.__name__ == 'Scene'):
                    drv.append((idb.name, fc.data_path, "SCENE var"))
        if "frame" in e: drv.append((idb.name, fc.data_path, e[:60]))
d["drivers_reading_scene_or_frame"] = drv[:20]
print("INSPECT", json.dumps(d, indent=1))
json.dump(d, open(os.path.join(HERE, "inspect_%s.json" % key), "w"), indent=1)
