"""RV65: marker sheet, window-faithful (sRGB overlay buffer composited in linear light over a background): the real marks() at the real size (UI scale 1.0),
live and recorded, plus the hovered joint dot, magnified 4x (nearest neighbour). -- <out> <label>   env PUPPET_CODE. Labels are added by compose (PIL)."""
import sys, os, json
import numpy as np, bpy, gpu
from mathutils import Matrix
A = sys.argv[sys.argv.index("--") + 1:]; OUT, LAB = A[0], A[1]
sys.path.insert(0, os.environ["PUPPET_CODE"]); import puppet_window as PW
gpu.init(); W, H = 300, 90
tx = gpu.types.GPUTexture((W, H), format='SRGB8_A8'); fb = gpu.types.GPUFrameBuffer(color_slots=(tx,))
def lin(c): c = np.asarray(c, float); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def enc(c): c = np.clip(np.asarray(c, float), 0, 1); return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
ST = [("pin location", dict(loc=1, rot=None, stop=False, lrot=False)), ("pin rotation", dict(loc=None, rot=1, stop=False, lrot=False)), ("lock stop", dict(loc=None, rot=None, stop=True, lrot=False)), ("lock rotation", dict(loc=None, rot=None, stop=False, lrot=True)), ("all four", dict(loc=1, rot=1, stop=True, lrot=True))]
if hasattr(PW, "_OP"): PW._OP[0] = 1.0
for bgn, bg in (("dark", (0.4, 0.4, 0.4)), ("light", (0.85, 0.85, 0.85)), ("skin", (0.86, 0.66, 0.55))):
    for rn, rec in (("live", ()), ("recorded", ("loc", "rot", "stop", "lrot"))):
        with fb.bind():
            fb.clear(color=(0, 0, 0, 0)); gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(Matrix(((2 / W, 0, 0, -1), (0, 2 / H, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))); gpu.state.blend_set('ALPHA')
            for i, (nm, st) in enumerate(ST): PW.marks(30 + i * 60, 45, st, 1.35, None, rec)
            ov = np.array(fb.read_color(0, 0, W, H, 4, 0, 'UBYTE').to_list(), dtype=np.uint8).reshape(H, W, 4)
        a = ov[..., 3:4] / 255.0; rgb = (enc(lin(np.array(bg)) * (1 - a) + lin(ov[..., :3] / 255.0)) * 255 + 0.5).astype(np.uint8)
        big = np.repeat(np.repeat(rgb, 4, axis=0), 4, axis=1); h, w = big.shape[:2]
        img = bpy.data.images.new("s", w, h, alpha=False); img.pixels = (np.concatenate([big, np.full((h, w, 1), 255, np.uint8)], axis=2).astype(np.float32) / 255.0).ravel()
        img.filepath_raw = os.path.join(OUT, "%s_sheet_%s_%s.png" % (LAB, rn, bgn)); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
print("SHEET done", flush=True)
