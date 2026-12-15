"""Compare packing a 4K 10-layer multilayer EXR with ten packed 4K float images (PNG pack). args: exr tmpdir"""
import sys, os, time
import numpy as np, bpy
exr, tmp = sys.argv[sys.argv.index("--")+1:][:2]
def save_stats(tag):
    p = os.path.join(tmp, tag + ".blend")
    t = time.time(); bpy.ops.wm.save_as_mainfile(filepath=p); ts = time.time() - t
    t = time.time(); bpy.ops.wm.open_mainfile(filepath=p); to = time.time() - t
    print("%s: blend %.1f MB, save %.1fs, open %.1fs" % (tag, os.path.getsize(p) / 1e6, ts, to), flush=True)
# A: multilayer EXR
im = bpy.data.images.load(exr); im.use_fake_user = True
t = time.time(); im.pack(); print("A pack multilayer EXR: %.2fs, packed %.1f MB" % (time.time() - t, im.packed_file.size / 1e6))
save_stats("A_" + os.path.basename(exr))
# B: ten 4K float images generated and packed (as the prototype)
bpy.ops.wm.read_factory_settings(use_empty=True)
rng = np.random.default_rng(2)
H, W = 2160, 3840
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
tp = 0; sz = 0
for i in range(10):
    img = bpy.data.images.new("L%d" % i, W, H, alpha=True, float_buffer=True)
    img.alpha_mode = 'PREMUL'
    a = np.zeros((H, W, 4), np.float32)
    m = ((xx // 300 + yy // 300) % 7 == i % 7)
    g = (np.sin(xx / (200 + 30 * i)) * 0.5 + 0.5) * (yy / H)
    a[..., 0] = g * 0.8; a[..., 1] = (1 - g) * 0.6; a[..., 2] = 0.3
    a[..., 3] = np.where(m, 1.0, 0.0); a[..., :3] *= a[..., 3:4]
    img.pixels.foreach_set(a.ravel())
    t = time.time(); img.pack(); tp += time.time() - t; sz += img.packed_file.size
    img.use_fake_user = True
print("B pack 10 float 4K images: %.1fs total, %.1f MB packed" % (tp, sz / 1e6))
save_stats("B_ten_images")
