import bpy, sys
rig = bpy.data.objects[sys.argv[sys.argv.index("--") + 1]]
names = sys.argv[sys.argv.index("--") + 2].split(",")
for n in names:
    p = rig.pose.bones[n]
    print("BONE", n, p.rotation_mode, "parent", p.parent.name if p.parent else None, [round(x,3) for x in p.bone.head_local], [round(x,3) for x in p.bone.tail_local], "x_axis", [round(x,2) for x in p.bone.matrix_local.col[0][:3]])
    for c in p.constraints:
        d = {k: getattr(c, k) for k in ("subtarget","owner_space","target_space","use_x","use_y","use_z","invert_x","invert_y","invert_z","mix_mode","min_y","max_y","use_limit_y","min_x","max_x","use_limit_x") if hasattr(c, k)}
        print("   CON", c.type, c.name, d)
