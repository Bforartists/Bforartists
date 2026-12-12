import sys, os, numpy as np, bpy
B = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/out/p65_pics/"); P = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/pictures/"); os.makedirs(P, exist_ok=True)
def load(p):
    im = bpy.data.images.load(p); w, h = im.size; a = (np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4) * 255).astype(np.uint8); bpy.data.images.remove(im); return a
def save(a, n):
    im = bpy.data.images.new(n, a.shape[1], a.shape[0], alpha=True); im.pixels = (a.astype(np.float32) / 255).ravel(); im.filepath_raw = P + n + ".png"; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
names = sorted(f[:-4] for f in os.listdir(B + "new") if f.endswith(".png") and os.path.exists(B + "old/" + f))
for n in names:
    a, b = load(B + "old/" + n + ".png"), load(B + "new/" + n + ".png"); sep = np.full((a.shape[0], 8, 4), 255, np.uint8); save(np.hstack([a, sep, b]), "p65_BEFORE_left_AFTER_right_" + n); print("composed", n)
for n in sorted(f[:-4] for f in os.listdir(B + "new") if f.startswith("opacity_")): save(load(B + "new/" + n + ".png"), "p65_AFTER_" + n)
# opacity 1.0 / 0.5 / 0.2 side by side, cropped to the figure
ims = [load(B + "new/opacity_%d.png" % v) for v in (100, 50, 20)]; sep = np.full((ims[0].shape[0], 8, 4), 255, np.uint8); save(np.hstack([ims[0], sep, ims[1], sep, ims[2]]), "p65_AFTER_opacity_100_50_20")
print("COMPOSED")
