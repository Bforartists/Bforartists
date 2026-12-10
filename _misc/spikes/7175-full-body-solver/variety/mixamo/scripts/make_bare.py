"""Derive the BARE Mixamo skeleton from the control rig file (the file holds no bare skeleton): keep the 25 deform bones, reparent each to its nearest deform ancestor, delete every control / mechanism bone, constraints and drivers.
The mesh keeps its vertex groups and armature modifier. Rest pose is unchanged. usage: ... --python make_bare.py -- <out.blend>"""
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
rig = bpy.data.objects["MX RIG BIPED Light"]
bpy.context.view_layer.objects.active = rig
for pb in rig.pose.bones:
    for c in list(pb.constraints): pb.constraints.remove(c)
if rig.animation_data:
    for d in list(rig.animation_data.drivers): rig.animation_data.drivers.remove(d)
bpy.ops.object.mode_set(mode='EDIT')
eb = rig.data.edit_bones
deform = {b.name for b in eb if b.use_deform}
par = {}
for b in eb:
    if b.name in deform:
        p = b.parent
        while p is not None and p.name not in deform: p = p.parent
        par[b.name] = p.name if p else None
for n, p in par.items():
    b = eb[n]; b.use_connect = False; b.parent = eb[p] if p else None
for b in [b for b in eb if b.name not in deform]: eb.remove(b)
bpy.ops.object.mode_set(mode='OBJECT')
for pb in rig.pose.bones: pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.scale = (1, 1, 1)
for c in list(rig.data.collections_all) if hasattr(rig.data, "collections_all") else []: pass
print("BARE bones", len(rig.data.bones), sorted(b.name for b in rig.data.bones))
bpy.ops.wm.save_as_mainfile(filepath=out, check_existing=False, compress=False)
