import sys, os, numpy as np, bpy
P = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/pictures/")
def load(n):
    im = bpy.data.images.load(P + n + ".png"); w, h = im.size; a = (np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4) * 255).astype(np.uint8); bpy.data.images.remove(im); return a
def save(a, n):
    im = bpy.data.images.new(n, a.shape[1], a.shape[0], alpha=True); im.pixels = (a.astype(np.float32) / 255).ravel(); im.filepath_raw = P + n + ".png"; im.file_format = 'PNG'; im.save()
for nm in ("zoom_inside_contact_hover50", "zoom_outside_timeless_pin", "marker_sheet_666666"):
    a, b = load("p34_old_" + nm), load("p34_new_" + nm); sep = np.full((a.shape[0], 8, 4), 255, np.uint8); save(np.hstack([a, sep, b]), "p34_BEFORE_left_AFTER_right_" + nm)
print("COMPOSED")
