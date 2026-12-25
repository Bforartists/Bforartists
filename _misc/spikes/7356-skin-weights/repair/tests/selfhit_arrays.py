# Issue #7356: world arrays of the first mesh and the deform bones, for the numpy model. Read-only.
import numpy as np


def arrays(objs, arm):
    o = objs[0]
    o.data.calc_loop_triangles()
    mw = np.array(o.matrix_world, np.float32)
    co = np.array([v.co[:] for v in o.data.vertices], np.float32)
    P = co @ mw[:3, :3].T + mw[:3, 3]
    tris = np.array([t.vertices for t in o.data.loop_triangles])
    am = np.array(arm.matrix_world, np.float32)
    bones = [b for b in arm.data.bones if b.use_deform]
    root = np.array([b.head_local[:] for b in bones], np.float32) @ am[:3, :3].T + am[:3, 3]
    tip = np.array([b.tail_local[:] for b in bones], np.float32) @ am[:3, :3].T + am[:3, 3]
    return P, tris, root, tip
