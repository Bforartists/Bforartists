import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, fb, bm
arm = fb.arm_obj(); mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]; deform = [b.name for b in arm.data.bones if b.use_deform]
Mo = np.array(mesh.matrix_world); X = bm.rest_vertices(mesh) @ Mo[:3, :3].T + Mo[:3, 3]
ev = bm.evaluated_mesh(mesh); l = bm.straight_lbs(mesh, arm, deform)
print("eval-rest", np.abs(ev - X).max() * 1e3, "lbs-rest", np.abs(l - X).max() * 1e3)
W = bm.weights(mesh, deform); print("wsum min/max", W.sum(1).min(), W.sum(1).max())
