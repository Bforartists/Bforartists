"""F9 check: stale deform-weight entries in the bound mesh, and whether a new vertex group starts empty.
  bforartists -b -Y --factory-startup <rig.blend> --python f9_stale_weights.py -- <out.json>"""
import bpy, sys, json, bmesh
mo = [o for o in bpy.data.objects if o.type == 'MESH'][0]
n_groups = len(mo.vertex_groups)
bm = bmesh.new(); bm.from_mesh(mo.data)
lay = bm.verts.layers.deform.active
stale_vertices = stale_entries = 0
if lay is not None:
    for v in bm.verts:
        bad = [k for k in v[lay].keys() if k >= n_groups]
        stale_entries += len(bad); stale_vertices += bool(bad)
bm.free()
g = mo.vertex_groups.new(name="probe_new_group")
nonempty = sum(1 for v in mo.data.vertices if any(x.group == g.index and x.weight > 0 for x in v.groups))
res = {"file": bpy.data.filepath.replace("\\", "/").split("/")[-1], "vertices": len(mo.data.vertices), "vertex_groups": n_groups, "has_deform_layer": lay is not None,
       "vertices_with_stale_entries": stale_vertices, "stale_entries": stale_entries, "new_group_starts_with_weighted_vertices": nonempty}
json.dump(res, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1)
print("F9", json.dumps(res))
