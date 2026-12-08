import bpy, sys, json
out = {}
vl = bpy.context.view_layer
print("FILE", bpy.data.filepath)
for o in bpy.data.objects:
    print("OBJ", o.name, o.type, "hide_vp", o.hide_viewport, "in_view_layer", o.name in vl.objects, "visible", (o.visible_get() if o.name in vl.objects else None), "scale", tuple(round(x,3) for x in o.scale), "loc", tuple(round(x,2) for x in o.location))
for t in bpy.data.texts: print("TEXT", t.name, len(t.as_string()))
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        a = o.data
        print("ARM", o.name, len(a.bones), "deform", sum(b.use_deform for b in a.bones), "pose_position", a.pose_position, "collections", len(a.collections_all))
        print("  props", {k: o.get(k) for k in o.keys() if not k.startswith('_')})
print("py", sys.version)
import numpy; print("numpy", numpy.__version__)
