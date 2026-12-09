import bpy, sys
rig = bpy.data.objects[sys.argv[sys.argv.index("--") + 1]]
for p in rig.pose.bones:
    for c in p.constraints:
        if c.type == 'IK':
            print("IKC", p.name, c.name, "use_stretch", c.use_stretch, "use_tail", c.use_tail, "rot", c.use_rotation, "iter", c.iterations, "chain", c.chain_count, "pole_angle", round(c.pole_angle,3))
    if p.ik_stretch > 0:
        print("IKSTRETCH", p.name, p.ik_stretch)
print("SOLVER", rig.pose.ik_solver)
