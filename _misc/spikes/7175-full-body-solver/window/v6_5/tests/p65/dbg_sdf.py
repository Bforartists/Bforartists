import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, gpu, rv65 as rv
from mathutils import Matrix
A = sys.argv[sys.argv.index("--") + 1:]; G = rv.init("steps", A[0]); PW = G["PW"]
gpu.init(); W, H = 100, 100; off = gpu.types.GPUOffScreen(W, H)
def ortho(w, h): return Matrix(((2 / w, 0, 0, -1), (0, 2 / h, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))
def rd(fn):
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=(0.4, 0.4, 0.4, 1)); gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(ortho(W, H)); gpu.state.blend_set('ALPHA'); fn(); buf = fb.read_color(0, 0, W, H, 4, 0, 'UBYTE')
    return np.array(buf.to_list(), dtype=np.uint8).reshape(H, W, 4)
for col in ((1, 1, 1, 0.9), (1, 1, 1, 1.0), (0.05, 0.05, 0.05, 0.9), (1, 0.5, 0, 1)):
    im = rd(lambda: PW._sdf_draw(0, 50, 50, 10, 0, col)); print("col", col, "centre", im[50, 50].tolist(), "corner of quad (50+11, 50+11)", im[61, 61].tolist(), "edge px", im[50, 60].tolist(), im[50, 61].tolist(), im[50, 62].tolist())
print("---- sequences")
def seq1(): PW._sdf_draw(0, 50, 50, 10, 0, (1, 1, 1, 0.9)); PW._sdf_draw(0, 50, 50, 8, 0, (1, 0.5, 0, 1))
im = rd(seq1); print("seq1 centre", im[50, 50].tolist(), "ring zone (r=9)", im[50, 59].tolist(), "outside r=10.5", im[50, 61].tolist(), "corner", im[61, 61].tolist(), im[60, 40].tolist())
def seq2(): PW.disc(50, 50, 10, (1, 1, 1, 0.9)); PW.disc(50, 50, 8, (1, 0.5, 0, 1))
im = rd(seq2); print("seq2 corner", im[61, 61].tolist(), im[50, 61].tolist())
def seq3(): PW._sdf_draw(0, 50, 50, 8, 0, (1, 0.5, 0, 1)); PW._sdf_draw(0, 50, 50, 10, 0, (1, 1, 1, 0.9))
im = rd(seq3); print("seq3 centre", im[50, 50].tolist(), "corner", im[61, 61].tolist())
def seq4(): PW.ring(50, 50, 20, 3.0, (1, 1, 1, 0.9)); PW.ring(50, 50, 20, 2.0, (1, 0.5, 0, 1))
im = rd(seq4); print("seq4 centre", im[50, 50].tolist(), "corner", im[70, 70].tolist(), im[30,30].tolist())
print("---- low alpha")
import blf
def a1(): PW.disc(50, 50, 10, (0.945, 0.345, 0.0, 0.16))
im = rd(a1); print("low alpha plain", im[50, 50].tolist())
def a2(): blf.size(0, 12); blf.position(0, 5, 5, 0); blf.draw(0, "x"); PW.disc(50, 50, 10, (0.945, 0.345, 0.0, 0.16))
im = rd(a2); print("low alpha after blf", im[50, 50].tolist())
def a3(): PW._OP[0] = 1.0; PW.disc(50, 50, 10, (0.945, 0.345, 0.0, 0.16)); PW.ring(50, 50, 30, 1.2, (0.1, 0.1, 0.1, 0.3))
im = rd(a3); print("low alpha disc then ring", im[50, 50].tolist(), im[50, 80].tolist())
