import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from rvlib import *
arm = arm_ob()
print("ARM", arm.name, tuple(arm.matrix_world.to_scale()), tuple(arm.location), [(o.name, o.parent.name if o.parent else None, tuple(o.matrix_world.to_scale())) for o in mesh_obs()])
for b in arm.data.bones:
    pb = arm.pose.bones[b.name]
    print("BONE %-28s par=%-24s conn=%d deform=%d mode=%s head=%s tail=%s" % (b.name, b.parent.name if b.parent else None, b.use_connect, b.use_deform, pb.rotation_mode,
          tuple(round(x, 3) for x in b.head_local), tuple(round(x, 3) for x in b.tail_local)))
R, m = build("probe_" + args()[0])
print("scale", R.scale, "K", R.K, "height", R.height, "N", R.S.N)
for i, n in enumerate(R.S.names): print("J", i, n, np.round(R.S.P0[i], 3))
