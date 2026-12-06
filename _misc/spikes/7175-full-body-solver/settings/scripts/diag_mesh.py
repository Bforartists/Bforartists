import bpy, sys
a = sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.open_mainfile(filepath=a[0], load_ui=False, use_scripts=False)
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0] if len(a) < 2 else bpy.data.objects[a[1]]
dg = bpy.context.evaluated_depsgraph_get()
n = 0
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    mods = [(m.type, getattr(m, "object", None) == rig if m.type == 'ARMATURE' else None, m.show_viewport) for m in ob.modifiers]
    ev = ob.evaluated_get(dg)
    if n < 25: print("MESH", ob.name, "vis", ob.visible_get(), "hide_vp", ob.hide_viewport, "nv", len(ob.data.vertices), "ev", len(ev.data.vertices), "groups", len(ob.vertex_groups), "parent", ob.parent.name if ob.parent else None, ptype := ob.parent_type, mods)
    n += 1
print("TOTAL meshes", n)
