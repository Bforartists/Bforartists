"""RV65 probe: (1) the blend state blf leaves behind, (2) builtin shader vs the v6.5 SDF shader on an sRGB target (the 3D view overlay buffer is SRGBA_8_8_8_8), (3) on a plain RGBA8 target. -- <out>"""
import sys, os, json
import numpy as np, bpy, gpu, blf
from mathutils import Matrix
from gpu_extras.batch import batch_for_shader
OUT = sys.argv[sys.argv.index("--") + 1]
CODE = os.environ["PUPPET_CODE"]; sys.path.insert(0, CODE)
gpu.init(); W, H = 64, 32; R = {}
def ortho(w, h): return Matrix(((2 / w, 0, 0, -1), (0, 2 / h, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))
import puppet_window as PW
off = gpu.types.GPUOffScreen(W, H)
with off.bind():
    gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(ortho(W, H))
    gpu.state.blend_set('ALPHA'); R["blend_before_text"] = gpu.state.blend_get()
    blf.size(0, 12); blf.color(0, 1, 1, 1, 1); blf.position(0, 2, 2, 0); blf.draw(0, "x"); R["blend_after_blf_draw"] = gpu.state.blend_get()
COL = (1.0, 0.55, 0.0, 1.0)
def run(fb_kind):
    if fb_kind == "srgb":
        tex = gpu.types.GPUTexture((W, H), format='SRGB8_A8'); fb = gpu.types.GPUFrameBuffer(color_slots=(tex,))
    else:
        tex = gpu.types.GPUTexture((W, H), format='RGBA8'); fb = gpu.types.GPUFrameBuffer(color_slots=(tex,))
    with fb.bind():
        fb.clear(color=(0, 0, 0, 0)); gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(ortho(W, H)); gpu.state.blend_set('ALPHA')
        sh = gpu.shader.from_builtin('UNIFORM_COLOR'); b = batch_for_shader(sh, 'TRIS', {"pos": [(2, 2), (30, 2), (30, 30), (2, 2), (30, 30), (2, 30)]}); sh.bind(); sh.uniform_float("color", COL); b.draw(sh)
        PW._OP[0] = 1.0; PW.square(48, 16, 14, COL)
        buf = fb.read_color(0, 0, W, H, 4, 0, 'UBYTE')
    a = np.array(buf.to_list(), dtype=np.uint8).reshape(H, W, 4)
    return dict(builtin_fill=a[16, 16].tolist(), sdf_square=a[16, 48].tolist(), sdf_ok=PW._sdf["ok"])
R["rgba8"] = run("rgba8"); R["srgb8_a8"] = run("srgb")
# what the eye sees: the stored byte is the displayed sRGB value
json.dump(R, open(os.path.join(OUT, "probe.json"), "w"), indent=1); print("RVP", json.dumps(R), flush=True)
