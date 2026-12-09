import bpy, sys
p = sys.argv[sys.argv.index("--") + 1]
with bpy.data.libraries.load(p, link=False) as (src, dst): dst.objects = list(src.objects)
rig = sorted([o for o in bpy.data.objects if o.type == 'ARMATURE'], key=lambda o: -len(o.data.bones))[0]
for n in ("lap.L", "leg.L", "foot.L", "Toe.L", "IKfoot.L", "IKtoe.L", "Bone.004", "waist", "waist.001"):
    if n not in rig.pose.bones: print(n, "missing"); continue
    pb = rig.pose.bones[n]; b = pb.bone
    print("%-10s parent=%-10s connect=%s deform=%s rotmode=%s lock_rot=%s cons=%s" % (n, b.parent.name if b.parent else None, b.use_connect, b.use_deform, pb.rotation_mode, tuple(pb.lock_rotation),
          [(c.type, c.name, getattr(c, "subtarget", ""), round(c.influence, 2), c.mute) for c in pb.constraints]))
if rig.animation_data:
    for d in rig.animation_data.drivers:
        print("DRIVER", d.data_path, d.driver.type, d.driver.expression, [(v.name, [(t.bone_target, t.transform_type) for t in v.targets]) for v in d.driver.variables])
