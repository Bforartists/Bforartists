"""Review: in a native private graph (motion path operator), does a driver reading scene.frame_current see the
evaluated frame? (In the hidden-scene approach it reads the user's scene and is wrong.)"""
import bpy, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
res = {}
for name, use_scene_var in (("scene_var", True), ("frame_var", False)):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e)
    fc = e.driver_add("location", 2); d = fc.driver; d.type = 'SCRIPTED'
    if use_scene_var:
        v = d.variables.new(); v.name = "sf"; v.type = 'SINGLE_PROP'; v.targets[0].id_type = 'SCENE'; v.targets[0].id = sc
        v.targets[0].data_path = "frame_current"; d.expression = "sf*0.01"
    else:
        d.expression = "frame*0.01"
sc.frame_start, sc.frame_end = 1, 30
sc.frame_set(20)
for o in sc.objects: o.select_set(True)
bpy.context.view_layer.objects.active = sc.objects[0]
bpy.ops.object.paths_calculate(display_type='RANGE', range='SCENE')
for o in sc.objects:
    mp = o.motion_path
    pts = [(mp.frame_start + i, round(p.co[2], 4)) for i, p in enumerate(mp.points)][::7] if mp else None
    res[o.name] = pts
res["scene_frame_after"] = sc.frame_current
print("RESULT", json.dumps(res))
json.dump(res, open(os.path.join(HERE, "r_scene_driver_private.json"), "w"), indent=1)
