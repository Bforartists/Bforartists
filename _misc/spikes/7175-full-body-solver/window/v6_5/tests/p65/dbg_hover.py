import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, gpu, rv65 as rv, draw65
from mathutils import Matrix
A = sys.argv[sys.argv.index("--") + 1:]; G = rv.init("steps", A[0]); PW = G["PW"]; C = G["C"]; S = G["S"]
gpu.init(); W, H = 1000, 700; off = gpu.types.GPUOffScreen(W, H)
def ortho(w, h): return Matrix(((2 / w, 0, 0, -1), (0, 2 / h, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))
area, clock, ctx, VU = draw65.install_real(PW, G, W, H, 1.0)
C.hover = "mixamorig:LeftLeg"
with off.bind():
    fb = gpu.state.active_framebuffer_get(); fb.clear(color=(0.4, 0.4, 0.4, 1)); gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(ortho(W, H)); gpu.state.blend_set('ALPHA')
    clock.t += 5; PW._draw_overlay()
    for _ in range(24): clock.t += 0.016; PW._draw_overlay()
    buf = fb.read_color(0, 0, W, H, 4, 0, 'UBYTE')
im = np.array(buf.to_list(), dtype=np.uint8).reshape(H, W, 4)
x, y = VU.location_3d_to_region_2d(None, None, C.joint_positions()[S.idx["mixamorig:LeftLeg"]]); print("jfade", C.jfade.alpha, "joint at", x, y)
print("row", [im[int(y) + 3, int(x) + k][:3].tolist() for k in range(0, 16, 2)])
print("blend_get", gpu.state.blend_get() if hasattr(gpu.state, "blend_get") else "none")
