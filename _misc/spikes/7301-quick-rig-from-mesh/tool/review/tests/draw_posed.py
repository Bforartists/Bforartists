"""draw_posed.py OUT RUN1 RUN2 ... - posed meshes from rv_pose.py .npz (results/<run>.npz): rest mesh faint, posed mesh grey,
edges stretched over 2x (rest length >= 0.1 median) red, over 1.5x orange. Two views per run (front XZ, top XY). Plain python + Pillow."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
REV = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
W, H = 400, 340


def panel(V0, Vp, E, a, b, title):
    im = Image.new('RGB', (W, H), '#2b2b2b'); d = ImageDraw.Draw(im)
    P = np.vstack([V0, Vp]); lo, hi = P.min(0), P.max(0)
    sc = min((W - 20) / max(hi[a] - lo[a], 1e-9), (H - 40) / max(hi[b] - lo[b], 1e-9))
    cx, cy = (lo[a] + hi[a]) / 2, (lo[b] + hi[b]) / 2
    pr = lambda p: (W / 2 + (p[a] - cx) * sc, (H + 20) / 2 - (p[b] - cy) * sc)
    El = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1); Lp = np.linalg.norm(Vp[E[:, 0]] - Vp[E[:, 1]], axis=1)
    r = np.where(El >= 0.1 * np.median(El), Lp / np.maximum(El, 1e-12), 1.0)
    idx = np.arange(len(E))
    if len(idx) > 30000:
        idx = np.random.default_rng(0).choice(len(E), 30000, replace=False)
    for i in idx:
        d.line([pr(V0[E[i, 0]]), pr(V0[E[i, 1]])], fill='#383838')
    for i in idx:
        d.line([pr(Vp[E[i, 0]]), pr(Vp[E[i, 1]])], fill='#8a8a8a')
    for i in np.where(r > 1.5)[0]:
        d.line([pr(Vp[E[i, 0]]), pr(Vp[E[i, 1]])], fill='#ff3030' if r[i] > 2 else '#e8963c', width=2)
    d.text((6, 4), title, fill='#dddddd')
    return im


out = os.path.join(REV, 'pics', sys.argv[1]); os.makedirs(out, exist_ok=True)
runs = sys.argv[2:]
sheet = Image.new('RGB', (W * 2, H * len(runs)), '#2b2b2b')
for k, run in enumerate(runs):
    z = np.load(os.path.join(REV, 'results', run + '.npz'))
    for vi, (a, b, nm) in enumerate(((0, 2, 'front'), (0, 1, 'top'))):
        sheet.paste(panel(z['V0'], z['Vp'], z['E'], a, b, run + ' ' + nm), (vi * W, k * H))
sheet.save(os.path.join(out, 'posed_%s.png' % '_'.join(r.split('/')[-1] for r in runs[:1])))
print('saved')
