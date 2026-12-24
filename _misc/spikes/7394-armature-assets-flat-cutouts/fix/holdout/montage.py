import bpy, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__))
tiles = []
for f in sorted(os.listdir(os.path.join(H, "sheets"))):
    if not f.startswith("h"): continue
    im = bpy.data.images.load(os.path.join(H, "sheets", f)); w, h = im.size
    a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)
    t = np.full((640, 640, 4), 0.2, np.float32); t[..., 3] = 1
    t[(640 - h) // 2:(640 - h) // 2 + h, (640 - w) // 2:(640 - w) // 2 + w] = a[:640, :640]
    tiles.append(t)
rows = [np.concatenate(tiles[i:i + 5], axis=1) for i in (0, 5)]
M = np.concatenate(rows[::-1], axis=0)[::2, ::2]
img = bpy.data.images.new("m", M.shape[1], M.shape[0]); img.pixels.foreach_set(np.ascontiguousarray(M).ravel())
img.filepath_raw = os.path.join(H, "sheets", "all.png"); img.file_format = 'PNG'; img.save()
