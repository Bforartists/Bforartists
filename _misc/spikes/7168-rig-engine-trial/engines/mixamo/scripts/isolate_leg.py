"""Cut one leg (left) out of mixamo__biped_light: keep only the bones the left-leg deform bones depend on
(parent, constraint target, pole target, driver variable bone; transitive), drop everything else, keep
the mesh vertices that belong to the left leg. Writes a small .blend + a json of what was kept."""
import bpy, sys, re, json, bmesh
out_blend, out_json = sys.argv[sys.argv.index("--")+1:][:2]
rig = [o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("MX RIG")][0]
arm = rig.data; pb = rig.pose.bones
def deps(name):
    d = set(); b = pb[name]
    if b.parent: d.add(b.parent.name)
    for c in b.constraints:
        for attr in ("subtarget","pole_subtarget"):
            if hasattr(c, attr) and getattr(c, attr) and getattr(c,"target",None)==rig if attr=="subtarget" else (hasattr(c,"pole_subtarget") and c.pole_subtarget and c.pole_target==rig):
                d.add(getattr(c, attr))
        if c.type=="IK":
            # IK chain bones depend on the target too: handled by the chain bones' own parent links; add chain bones
            cur=b; n=c.chain_count or 999
            for i in range(n-1):
                if cur.parent: d.add(cur.parent.name); cur=cur.parent
                else: break
    return d
drv = {}
for fc in rig.animation_data.drivers:
    m = re.match(r'pose\.bones\["([^"]+)"\]', fc.data_path)
    if not m: continue
    s = drv.setdefault(m.group(1), set())
    for v in fc.driver.variables:
        for t in v.targets:
            if t.id == rig:
                mm = re.match(r'pose\.bones\["([^"]+)"\]', t.data_path or "")
                if mm: s.add(mm.group(1))
                if t.bone_target: s.add(t.bone_target)
seed = ["mixamorig:LeftUpLeg","mixamorig:LeftLeg","mixamorig:LeftFoot","mixamorig:LeftToeBase","mixamorig:LeftToe_End"]
keep = set(); todo = list(seed)
while todo:
    n = todo.pop()
    if n in keep: continue
    keep.add(n)
    todo += list(deps(n)) + list(drv.get(n, ()))
# a driver on a kept bone's property may live on another bone (the switch): bones driving kept bones' constraints were added through drv above
print("KEPT", len(keep), "of", len(pb))
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
for eb in list(arm.edit_bones):
    if eb.name not in keep: arm.edit_bones.remove(eb)
bpy.ops.object.mode_set(mode='OBJECT')
# drop drivers on removed bones
for fc in list(rig.animation_data.drivers):
    m = re.match(r'pose\.bones\["([^"]+)"\]', fc.data_path)
    if m and m.group(1) not in keep: rig.animation_data.drivers.remove(fc)
# mesh: keep left-leg vertices
mesh = [o for o in bpy.data.objects if o.type=="MESH" and o.find_armature()==rig][0]
gi = {g.index: g.name for g in mesh.vertex_groups}
leg_groups = {n for n in keep if n.startswith("mixamorig:LeftUpLeg") or n.startswith("mixamorig:LeftLeg") or n.startswith("mixamorig:LeftFoot") or n.startswith("mixamorig:LeftToe")}
bm = bmesh.new(); bm.from_mesh(mesh.data); dl = bm.verts.layers.deform.active
dele = []
for v in bm.verts:
    w = {gi[k]: x for k, x in v[dl].items()}
    top = max(w, key=w.get) if w else None
    if top not in leg_groups: dele.append(v)
bmesh.ops.delete(bm, geom=dele, context='VERTS'); bm.to_mesh(mesh.data); bm.free()
for g in list(mesh.vertex_groups):
    if g.name not in keep: mesh.vertex_groups.remove(g)
for md in list(mesh.modifiers):
    pass
# unused widgets
used = {b.custom_shape for b in pb if b.custom_shape}
for o in list(bpy.data.objects):
    if o.name.startswith("cs_") and o not in used: bpy.data.objects.remove(o)
for c in list(arm.collections_all):
    pass
# remove other objects (nothing else needed)
bpy.ops.wm.save_as_mainfile(filepath=out_blend, copy=True)
nb = len(arm.bones)
info = {"kept_bones": sorted(keep), "n_bones": nb, "n_mesh_verts": len(mesh.data.vertices),
        "removed_vgroup_remaining": [g.name for g in mesh.vertex_groups]}
json.dump(info, open(out_json,"w"), indent=1)
print("ISOLATE DONE", nb, len(mesh.data.vertices))
