"""R4: open a built file (plain Blender or Bforartists, -Y) and read it without any prototype code: text blocks, parts, ids,
drivers (valid or not), constraints, sockets, vertex groups.  -- <result name>"""
import bpy, sys, os, json
RV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = sys.argv[sys.argv.index("--") + 1]
res = dict(program=bpy.app.version_string, file=os.path.basename(bpy.data.filepath), texts=len(bpy.data.texts), armatures={})
for o in bpy.data.objects:
    if o.type != 'ARMATURE':
        continue
    a = o.data
    ids = [int(b["bfa_rig_id"]) for b in a.bones if "bfa_rig_id" in b] + [int(c["bfa_rig_id"]) for c in a.collections_all if "bfa_rig_id" in c]
    drv = o.animation_data.drivers if o.animation_data else []
    bpy.context.view_layer.update()
    res["armatures"][o.name] = dict(version=a.get("bfa_rig_version"), parts=sorted(c.name for c in a.collections_all if "bfa_rig_kind" in c), bones=len(a.bones),
        ids=len(ids), ids_unique=len(ids) == len(set(ids)), drivers=len(drv), drivers_invalid=sum(1 for f in drv if not f.driver.is_valid),
        constraints=sum(len(p.constraints) for p in o.pose.bones), sockets={b.name: b["bfa_rig_socket"] for b in a.bones if "bfa_rig_socket" in b})
res["meshes"] = {o.name: dict(groups=len(o.vertex_groups), modifiers=[m.type for m in o.modifiers], parent=o.parent.name if o.parent else None) for o in bpy.data.objects if o.type == 'MESH'}
json.dump(res, open(os.path.join(RV, "results", out), "w"), indent=1)
print("R4", json.dumps(res)[:1500])
