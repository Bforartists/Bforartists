"""draw_rigs.py - pictures of rigs from results/<tag>/<mesh>.json and dump/<mesh>.npz: front (XZ), side (YZ), top (XY).
Mesh grey, bones blue, joints green, root orange. Optional second tag drawn as a row below (before / after).
Usage: python draw_rigs.py OUTDIR TAG1[,TAG2] mesh1 mesh2 ... (plain python + Pillow)"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
REV = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
W, H = 420, 360
VIEWS = [('front', 0, 2), ('side', 1, 2), ('top', 0, 1)]


def panel(mesh, res, view, title):
    im = Image.new('RGB', (W, H), '#2b2b2b')
    d = ImageDraw.Draw(im)
    V, E = mesh['V'], mesh['E']
    _, a, b = view
    lo = V.min(0); hi = V.max(0)
    span = max(hi[a] - lo[a], hi[b] - lo[b], 1e-9)
    sc = min((W - 30) / max(hi[a] - lo[a], 1e-9), (H - 50) / max(hi[b] - lo[b], 1e-9))
    cx, cy = (lo[a] + hi[a]) / 2, (lo[b] + hi[b]) / 2
    def pr(p):
        return (W / 2 + (p[a] - cx) * sc, (H + 20) / 2 - (p[b] - cy) * sc)
    if len(E) > 40000:
        E = E[np.random.default_rng(0).choice(len(E), 40000, replace=False)]
    for e in E:
        d.line([pr(V[e[0]]), pr(V[e[1]])], fill='#5a5a5a')
    if res:
        bl = res['bones']
        for bo in bl:     # unconnected parent link (as Blender draws it): dotted from the parent's tail to the child's head
            if bo.get('parent', -1) >= 0 and not bo.get('connect'):
                a_, b_ = pr(bl[bo['parent']]['tail']), pr(bo['head'])
                for k in range(0, 10, 2):
                    d.line([(a_[0] + (b_[0] - a_[0]) * k / 10, a_[1] + (b_[1] - a_[1]) * k / 10), (a_[0] + (b_[0] - a_[0]) * (k + 1) / 10, a_[1] + (b_[1] - a_[1]) * (k + 1) / 10)], fill='#d9a441', width=1)
        for bo in res['bones']:
            d.line([pr(bo['head']), pr(bo['tail'])], fill='#6fb6e8', width=3)
        for bo in res['bones']:
            for p in (bo['head'], bo['tail']):
                x, y = pr(p); d.ellipse([x - 3, y - 3, x + 3, y + 3], fill='#9bd36a')
        r0 = res['bones'][0]['head']; x, y = pr(r0); d.ellipse([x - 5, y - 5, x + 5, y + 5], fill='#e8963c')
    d.text((6, 4), title, fill='#dddddd')
    return im


def main():
    out = os.path.join(REV, 'pics', sys.argv[1]); os.makedirs(out, exist_ok=True)
    tags = sys.argv[2].split(',')
    for m in sys.argv[3:]:
        z = np.load(os.path.join(REV, 'dump', m + '.npz'))
        mesh = {'V': z['V'].astype(float), 'E': z['E']}
        sheet = Image.new('RGB', (W * 3, H * len(tags)), '#2b2b2b')
        for ti, t in enumerate(tags):
            f = os.path.join(REV, 'results', t, m + '.json')
            res = json.load(open(f)) if os.path.exists(f) else None
            for vi, v in enumerate(VIEWS):
                ttl = '%s %s %s: %s bones, %s chains (truth %s / %s)' % (t, m, v[0], res and res['nbones'], res and res['nchains'], res and res['truth_bones'], res and res['truth_chains'])
                sheet.paste(panel(mesh, res, v, ttl), (vi * W, ti * H))
        sheet.save(os.path.join(out, m + '.png'))
        print('saved', m)


main()
