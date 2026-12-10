# bforartists -b final_<tag>.blend --python verify_reload.py -- <tmpdir> <tag> <float 0|1>
# Checks the saved file: the layer images and the flat equal the final recorded state, no orphan images.
import bpy, numpy as np, sys, os, json
d, tag, flt = sys.argv[sys.argv.index("--") + 1:][:3]
flt = flt == "1"
tol = 0.0 if flt else 0.5 / 255 + 1e-6
rec = np.load(os.path.join(d, "final_%s.npz" % tag))
meta = json.load(open(os.path.join(d, "final_%s.json" % tag)))
def pix(im):
    p = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(p)
    return p.reshape(im.size[1], im.size[0], 4)
out = []
flat = bpy.data.images["flat"]
st = flat["bfa_paint"]
for i in range(st["count"]):
    im = st["layers"]["L%03d" % i]["image"]
    a = pix(im); b = rec["L%d" % i]
    n = int((np.abs(a - b).max(axis=2) > tol).sum())
    out.append("layer %d %s packed=%s float=%s differs=%d px (maxabs %.3g)" % (i, im.name, bool(im.packed_file), im.is_float, n, float(np.abs(a - b).max())))
a = pix(flat); b = rec["flat"]
out.append("flat packed=%s differs=%d px (maxabs %.3g)" % (bool(flat.packed_file), int((np.abs(a - b).max(axis=2) > tol).sum()), float(np.abs(a - b).max())))
names = sorted(im.name for im in bpy.data.images)
out.append("images in file: %s" % names)
out.append("expected (from session, minus editor tmp): %s" % meta["images"])
used = {st["layers"]["L%03d" % i]["image"].name for i in range(st["count"])} | {"flat", "src_img", "extra"}
out.append("orphans (not flat/src/extra/layer): %s" % sorted(set(names) - used))
open(os.path.join(d, "reload_%s.txt" % tag), "w").write("\n".join(out))
print("\n".join(out))
