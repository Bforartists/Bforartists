import bpy, sys
a = sys.argv[sys.argv.index("--")+1:]
bpy.ops.wm.open_mainfile(filepath=a[0], load_ui=False, use_scripts=False)
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and (len(a) < 2 or o.name == a[1])][0]
dg = bpy.context.evaluated_depsgraph_get()
tot = 0
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    am = [m for m in ob.modifiers if m.type == 'ARMATURE' and m.object == rig]
    bp = ob.parent == rig and ob.parent_type == 'BONE'
    if am or bp:
        ev = ob.evaluated_get(dg)
        print("SKINNED", ob.name, "vis", ob.visible_get(), "nv", len(ob.data.vertices), "ev", len(ev.data.vertices), "groups", len(ob.vertex_groups), "mods", [m.type for m in ob.modifiers], "bone-parent" if bp else "", ob.parent_bone if bp else "")
        tot += 1
print("SKINNED_TOTAL", tot, "rig", rig.name)
