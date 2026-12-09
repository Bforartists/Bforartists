"""Keep only the mesh vertices whose strongest weight is a left-leg bone (as the tester's isolate_leg.py does), so the
engine-made single leg carries the same mesh as the cut leg.  usage: trim_mesh.py <out.blend>"""
import bpy, bmesh, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *

out = args()[0]
rig = rig_obj()
legs = {n for n in deform(rig) if n.startswith("mixamorig:Left")}
for m in [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig]:
    gi = {g.index: g.name for g in m.vertex_groups}
    bm = bmesh.new(); bm.from_mesh(m.data); dl = bm.verts.layers.deform.active
    dele = []
    for v in bm.verts:
        w = {gi[k]: x for k, x in v[dl].items()} if dl else {}
        top = max(w, key=w.get) if w else None
        if top not in legs:
            dele.append(v)
    bmesh.ops.delete(bm, geom=dele, context="VERTS"); bm.to_mesh(m.data); bm.free()
    for g in list(m.vertex_groups):
        if g.name not in rig.data.bones:
            m.vertex_groups.remove(g)
    print("TRIM", m.name, len(m.data.vertices))
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
