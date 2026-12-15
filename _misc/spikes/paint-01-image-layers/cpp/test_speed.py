import bpy, numpy as np, sys, os, time, statistics, gc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
sizes = [int(s) for s in os.environ.get("SIZES", "2048,4096,8192").split(",")]
counts = [5, 30]
print("RESULT size,type,layers,region,median_ms,min_ms,reps")
for flt in (False, True):
    for n in counts:
        for sz in sizes:
            gb = sz * sz * 4 * (4 if flt else 1) * (n + 1) / 2**30
            if gb > 45:
                print("RESULT %d,%s,%d,SKIPPED (%.1f GB)" % (sz, "float" if flt else "byte", n, gb)); continue
            flat = make_img("f", sz, sz, flt)
            rng = np.random.default_rng(1)
            build_stack(flat, [dict(name="L%d" % i, color=[rng.random(), rng.random(), rng.random(), 0.6], opacity=0.8, blend=0) for i in range(n)])
            for region, kw in (("whole", {}), ("256x256", dict(x=sz // 2, y=sz // 2, width=256, height=256))):
                reps = 5 if region == "whole" and sz >= 4096 else 9
                ts = []
                for _ in range(reps):
                    t = time.perf_counter(); bpy.ops.image.bfa_layers_flatten(image="f", **kw); ts.append((time.perf_counter() - t) * 1000)
                print("RESULT %d,%s,%d,%s,%.1f,%.1f,%d" % (sz, "float" if flt else "byte", n, region, statistics.median(ts), min(ts), reps), flush=True)
            for im in list(bpy.data.images):
                bpy.data.images.remove(im)
            gc.collect()
