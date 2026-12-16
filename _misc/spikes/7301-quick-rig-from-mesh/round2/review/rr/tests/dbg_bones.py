import bpy, numpy as np
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
M = np.array(arm.matrix_world)
for b in arm.data.bones:
    h = M[:3, :3] @ np.array(b.head_local) + M[:3, 3]; t = M[:3, :3] @ np.array(b.tail_local) + M[:3, 3]
    print('%-14s par %-12s conn %d head %s tail %s' % (b.name, b.parent.name if b.parent else None, b.use_connect, np.round(h, 4).tolist(), np.round(t, 4).tolist()))
