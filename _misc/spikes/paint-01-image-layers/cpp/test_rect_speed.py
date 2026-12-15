# Rectangle flatten cost on a 4K image, real alpha content (with transparent holes) in every layer.
import bpy, numpy as np, sys, os, time, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import make_img
SZ = 4096
rng = np.random.default_rng(3)
base = rng.random((SZ, SZ, 4), dtype=np.float32)
print("RESULT type,modes,layers,rect,median_ms,min_ms")
for flt in (False, True):
    for modes in ("all-mix", "mix/add/mul/screen"):
        for n in (5, 30):
            f = make_img("f", SZ, SZ, flt); grp = {}
            for i in range(n):
                a = np.clip(base[..., 3:4] * (0.6 + 0.4 * ((i * 7) % 5) / 4) + 0.1, 0, 1)
                a = np.where(np.roll(base[..., 0:1], i * 13, axis=0) < 0.25, 0, a).astype(np.float32)  # ~25% holes
                rgb = np.roll(base[..., :3], i * 31, axis=1)
                arr = np.concatenate([rgb * a if flt else rgb, a], -1).astype(np.float32)
                li = make_img("f.L%d" % i, SZ, SZ, flt); li.pixels.foreach_set(arr.ravel())
                mode = 0 if modes == "all-mix" or i == 0 else (1, 3, 13)[i % 3]
                grp["L%03d" % i] = {"image": li, "visible": 1, "opacity": 0.8, "blend": mode}
            f["bfa_paint"] = {"version": 1, "active": n - 1, "count": n, "layers": grp}
            bpy.ops.image.bfa_layers_flatten(image="f")
            for sz in (256, 512, 1024, 2048):
                ts = []
                for k in range(9):
                    t = time.perf_counter(); bpy.ops.image.bfa_layers_flatten(image="f", x=500 + k * 7, y=600, width=sz, height=sz); ts.append((time.perf_counter() - t) * 1000)
                print("RESULT %s,%s,%d,%d,%.2f,%.2f" % ("float" if flt else "byte", modes, n, sz, statistics.median(ts), min(ts)), flush=True)
            ts = []
            for k in range(3):
                t = time.perf_counter(); bpy.ops.image.bfa_layers_flatten(image="f"); ts.append((time.perf_counter() - t) * 1000)
            print("RESULT %s,%s,%d,whole 4096,%.1f,%.1f" % ("float" if flt else "byte", modes, n, statistics.median(ts), min(ts)), flush=True)
            for im in list(bpy.data.images): bpy.data.images.remove(im)
