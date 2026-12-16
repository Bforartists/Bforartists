"""draw_heldout.py - contact sheet of the review's held-out shapes: mesh edges grey, truth chains blue (joints = truth bone nodes), front (XZ), side (YZ), top (XY). Plain python + Pillow."""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw
H3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'heldout3')
W, Hh = 330, 300
names = sys.argv[1].split(',') if len(sys.argv) > 1 else list(json.load(open(os.path.join(H3, 'out', 'manifest.json'))))


def panel(V, F, sk, a, b, title):
    im = Image.new('RGB', (W, Hh), '#2b2b2b'); d = ImageDraw.Draw(im)
    lo, hi = V.min(0), V.max(0)
    sc = min((W - 20) / max(hi[a] - lo[a], 1e-9), (Hh - 40) / max(hi[b] - lo[b], 1e-9))
    cx, cy = (lo[a] + hi[a]) / 2, (lo[b] + hi[b]) / 2
    pr = lambda p: (W / 2 + (p[a] - cx) * sc, (Hh + 20) / 2 - (p[b] - cy) * sc)
    E = np.unique(np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    if len(E) > 20000:
        E = E[np.random.default_rng(0).choice(len(E), 20000, replace=False)]
    for e in E:
        d.line([pr(V[e[0]]), pr(V[e[1]])], fill='#555555')
    N = np.array(sk['nodes'])[:, :3]
    for c in sk['chains']:
        p = c['nodes']
        for i, j in zip(p[:-1], p[1:]):
            d.line([pr(N[i]), pr(N[j])], fill='#6fb6e8', width=2)
        for i in p:
            x, y = pr(N[i]); d.ellipse([x - 2, y - 2, x + 2, y + 2], fill='#9bd36a')
    d.text((6, 4), title, fill='#dddddd')
    return im


sheet = Image.new('RGB', (W * 3, Hh * len(names)), '#2b2b2b')
for k, n in enumerate(names):
    z = np.load(os.path.join(H3, 'dump', n + '.npz'))
    sk = json.load(open(os.path.join(H3, 'out', n + '.skel.json')))
    tb = sum(len(c['nodes']) - 1 for c in sk['chains'])
    for vi, (a, b, nm) in enumerate(((0, 2, 'front'), (1, 2, 'side'), (0, 1, 'top'))):
        sheet.paste(panel(z['V'].astype(float), z['F'], sk, a, b, '%s %s  truth %d chains %d bones' % (n, nm, len(sk['chains']), tb)), (vi * W, k * Hh))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pics', 'heldout3_truth.png')
sheet.save(out); print('saved', out)
