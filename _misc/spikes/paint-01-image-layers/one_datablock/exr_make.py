"""Make multilayer EXRs with OpenImageIO inside Blender's python. args: outdir W H nlayers
Blender multilayer naming: <Layer>.<Pass>.<channel>"""
import sys, os, time
import numpy as np
import OpenImageIO as oiio
outdir, W, H, N = sys.argv[sys.argv.index("--")+1:][:4]
W, H, N = int(W), int(H), int(N)
os.makedirs(outdir, exist_ok=True)
rng = np.random.default_rng(1)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
def layer_px(i):
    a = np.zeros((H, W, 4), np.float32)
    # smooth gradient + shapes + faint grain: a plausible painted layer
    g = (np.sin(xx / (200 + 30 * i)) * 0.5 + 0.5) * (yy / H)
    m = ((xx // 300 + yy // 300) % 7 == i % 7)
    a[..., 0] = g * 0.8; a[..., 1] = (1 - g) * 0.6; a[..., 2] = 0.3 + 0.05 * i
    a[..., :3] += rng.normal(0, 0.004, (H, W, 3)).astype(np.float32)
    a[..., 3] = np.where(m, 1.0, 0.0)
    a[..., :3] *= a[..., 3:4]   # premultiplied
    return a
layers = [layer_px(i) for i in range(N)]
names = ["Layer%02d" % i for i in range(N)]
for comp in ("none", "zip", "piz", "dwaa", "dwab"):
    for fmt, tag in ((oiio.HALF, "half"), (oiio.FLOAT, "float")):
        if comp == "dwaa" and tag == "float": continue
        fn = os.path.join(outdir, "ml_%s_%s_%d.exr" % (comp, tag, N))
        chn = []
        for n in names: chn += ["%s.Combined.%s" % (n, c) for c in "RGBA"]
        spec = oiio.ImageSpec(W, H, 4 * N, fmt)
        spec.channelnames = tuple(chn)
        spec.attribute("compression", comp)
        data = np.concatenate(layers, axis=2)
        t = time.time()
        out = oiio.ImageOutput.create(fn); out.open(fn, spec); out.write_image(data); out.close()
        print("%-6s %-5s %8.1f MB  %.1fs" % (comp, tag, os.path.getsize(fn) / 1e6, time.time() - t), flush=True)
