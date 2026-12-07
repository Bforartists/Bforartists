import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
rigload.open_rig("doll")
out = {}
for n in ("Text.000", "Text.001", "Plane", "Plane.006"):
    o = bpy.data.objects[n]; me = o.data
    out[n] = dict(v=[tuple(v.co) for v in me.vertices], e=[tuple(e.vertices) for e in me.edges], f=[tuple(p.vertices) for p in me.polygons])
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/doll/results/textmesh.json", "w"))
