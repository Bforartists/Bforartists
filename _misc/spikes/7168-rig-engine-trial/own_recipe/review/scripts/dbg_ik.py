import bpy, sys
rig = bpy.data.objects[sys.argv[sys.argv.index("--") + 1]]
names = sys.argv[sys.argv.index("--") + 2].split(",")
for p in rig.pose.bones:
    for c in p.constraints:
        if c.type == 'IK' or p.name in names:
            print("CON", p.name, c.type, c.name, "mute", c.mute, "inf", round(c.influence, 3),
                  getattr(c, "subtarget", None), getattr(c, "pole_subtarget", None), getattr(c, "chain_count", None),
                  [(t.subtarget, t.weight) for t in c.targets] if c.type == 'ARMATURE' else "")
for n in names:
    if n in rig.pose.bones:
        p = rig.pose.bones[n]
        print("BONE", n, "parent", p.parent.name if p.parent else None, "ik_stretch", p.ik_stretch,
              "lock_ik", p.lock_ik_x, p.lock_ik_y, p.lock_ik_z, "props", {k: p[k] for k in p.keys() if not k.startswith("_")})
for fc in (rig.animation_data.drivers if rig.animation_data else []):
    if any(n in fc.data_path for n in names):
        print("DRV", fc.data_path, fc.driver.type, fc.driver.expression,
              [(v.name, v.type, v.targets[0].data_path, v.targets[0].bone_target) for v in fc.driver.variables])
