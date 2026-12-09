"""Numeric comparison of OpenGL vs Vulkan images (plain python + numpy, run with system python)."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zlib, struct
from gcommon_png import load_png, save_png
HERE = os.path.dirname(os.path.abspath(__file__)); IMG = os.path.join(HERE, "img")
out = {}
for size in "SML":
    for st in ("depth", "naive", "xray", "depth_sil", "skeleton", "noghost"):
        pa = os.path.join(IMG, "opengl_%s_%s.png" % (size, st)); pb = os.path.join(IMG, "vulkan_%s_%s.png" % (size, st))
        if not (os.path.exists(pa) and os.path.exists(pb)): continue
        a = load_png(pa).astype(np.int16); b = load_png(pb).astype(np.int16)
        d = np.abs(a - b)
        dm = d[..., :3].max(2)
        r = dict(mean_per_channel=[round(float(d[..., c].mean()), 4) for c in range(4)], max_per_channel=[int(d[..., c].max()) for c in range(4)],
                 pixels_differing=int((dm > 0).sum()), pixels_diff_gt8=int((dm > 8).sum()), pixels_diff_gt32=int((dm > 32).sum()), total_pixels=int(dm.size))
        # where: near an edge of the (non-background) coverage?
        bg = (a[..., :3] == a[0, 0, :3]).all(2)
        from numpy import roll
        edge = bg ^ roll(bg, 1, 0) | bg ^ roll(bg, -1, 0) | bg ^ roll(bg, 1, 1) | bg ^ roll(bg, -1, 1)
        for _ in range(2): edge = edge | roll(edge, 1, 0) | roll(edge, -1, 0) | roll(edge, 1, 1) | roll(edge, -1, 1)
        big = dm > 8
        r["diff_gt8_within_2px_of_silhouette_edge_pct"] = round(100 * float((big & edge).sum()) / max(1, big.sum()), 1) if big.any() else None
        r["diff_gt8_in_background_pct"] = round(100 * float((big & bg).sum()) / max(1, big.sum()), 1) if big.any() else None
        r["bbox_of_diff_gt8"] = None if not big.any() else [int(np.where(big.any(0))[0].min()), int(np.where(big.any(1))[0].min()), int(np.where(big.any(0))[0].max()), int(np.where(big.any(1))[0].max())]
        out["%s_%s" % (size, st)] = r
        diff_img = np.zeros(a.shape, np.uint8); diff_img[..., :3] = np.clip(d[..., :3] * 8, 0, 255).astype(np.uint8); diff_img[..., 3] = 255
        save_png(os.path.join(IMG, "diff_%s_%s.png" % (size, st)), diff_img)
for n in ("linewidth", "linewidth3"):
    pa = os.path.join(IMG, "opengl_%s.png" % n); pb = os.path.join(IMG, "vulkan_%s.png" % n)
    if os.path.exists(pa) and os.path.exists(pb):
        a = load_png(pa).astype(np.int16); b = load_png(pb).astype(np.int16); d = np.abs(a - b)
        out[n] = dict(mean=round(float(d[..., :3].mean()), 4), max=int(d.max()), pixels_differing=int((d[..., :3].max(2) > 0).sum()))
json.dump(out, open(os.path.join(HERE, "p2_compare.json"), "w"), indent=1)
for k, v in out.items(): print(k, json.dumps(v))
