import bpy, sys
rig = bpy.data.objects["RC RIG BIPED Light"]
dg = bpy.context.evaluated_depsgraph_get()
ev = rig.evaluated_get(dg)
n = 0
for fc in rig.animation_data.drivers:
    try:
        v = ev.path_resolve(fc.data_path)
        if fc.array_index >= 0 and hasattr(v, "__len__"):
            v = v[fc.array_index]
        float(v)
    except Exception as e:
        n += 1
        if n <= 4:
            print("UNREAD", fc.data_path, fc.array_index, repr(e)[:120], [ (t.id.name if t.id else None, t.data_path) for var in fc.driver.variables for t in var.targets][:2])
print("UNREAD_TOTAL", n)
for bn in ("subeyes", "ik_arm_L.003"):
    print("CONS", bn, [(c.name, c.type, len(c.targets) if c.type == 'ARMATURE' else None) for c in rig.pose.bones[bn].constraints])
