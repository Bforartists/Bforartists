"""render_pose.py OUT.png MESH TAG1[:label] TAG2[:label] ... [--views front,q34] - flat-shaded pictures of posed meshes from rr/results/look/<tag>/<mesh>.npz
(painter's algorithm with Pillow, no GPU): grey surface lit from the camera side, faces with an edge stretched over 1.5 x orange, over 2 x red, squashed under 0.6 x purple;
posed bones blue (heads green), the rest pose's outline faint. One row per tag, one column per view. Plain python + Pillow."""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw
RR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'rr')
W, H = 420, 380
args = [x for x in sys.argv[1:] if not x.startswith('--')]
opt = dict(x[2:].split('=') for x in sys.argv[1:] if x.startswith('--'))
out, mesh, tags = args[0], args[1], args[2:]
VIEWS = {'front': (0.0, 0.0), 'q34': (35.0, 20.0), 'side': (90.0, 0.0), 'top': (0.0, 89.0), 'back34': (215.0, 20.0)}
views = opt.get('views', 'front,q34').split(',')
zoom = opt.get('zoom')     # "x,y,z,r": a box of half size r around a point


def cam(az, el):
    a, e = np.radians(az), np.radians(el)
    f = np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), -np.sin(e)])   # looking direction (az 0 = along +Y, the front of a -Y facing shape)
    f = f / np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0]); r = r / max(np.linalg.norm(r), 1e-9) if np.linalg.norm(r) > 1e-6 else np.array([1.0, 0, 0])
    u = np.cross(r, f)
    return f, -r, u


def panel(z, view, title, box=None):
    V0, Vp, F, B1 = z['V0'], z['Vp'], z['F'], z['B1']
    f, r, u = cam(*VIEWS[view])
    P = np.vstack([V0, Vp]) if box is None else box
    X = lambda p: np.stack([p @ r, p @ u, p @ f], -1)
    Q = X(Vp); Q0 = X(V0)
    lo, hi = X(P)[:, :2].min(0), X(P)[:, :2].max(0)
    sc = min((W - 20) / max(hi[0] - lo[0], 1e-9), (H - 40) / max(hi[1] - lo[1], 1e-9))
    cx, cy = (lo + hi) / 2
    S = lambda q: np.stack([W / 2 + (q[..., 0] - cx) * sc, (H + 20) / 2 - (q[..., 1] - cy) * sc], -1)
    im = Image.new('RGB', (W, H), '#2b2b2b'); d = ImageDraw.Draw(im)
    # faint rest outline: rest-pose vertices as dots
    s0 = S(Q0)
    for x, y in s0[::max(1, len(s0) // 6000)]:
        d.point((float(x), float(y)), fill='#404040')
    tri = Q[F]                                   # (m,3,3)
    n = np.cross(Vp[F[:, 1]] - Vp[F[:, 0]], Vp[F[:, 2]] - Vp[F[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-18)
    shade = 0.25 + 0.7 * np.abs(n @ f)
    def elen(V):
        return np.stack([np.linalg.norm(V[F[:, i]] - V[F[:, (i + 1) % 3]], axis=1) for i in range(3)], 1)
    L0, L1 = elen(V0), elen(Vp)
    med = np.median(L0)
    ratio = np.where(L0 >= 0.1 * med, L1 / np.maximum(L0, 1e-12), 1.0)
    rmax, rmin = ratio.max(1), ratio.min(1)
    order = np.argsort(-tri[:, :, 2].mean(1))      # far first
    s = S(tri)
    for i in order:
        g = shade[i]
        if rmax[i] > 2.0:
            col = (int(230 * g + 25), int(50 * g), int(40 * g))
        elif rmax[i] > 1.5:
            col = (int(232 * g), int(150 * g), int(60 * g))
        elif rmin[i] < 0.6:
            col = (int(170 * g), int(90 * g), int(200 * g))
        else:
            col = (int(190 * g), int(190 * g), int(190 * g))
        d.polygon([tuple(p) for p in s[i]], fill=col)
    b = S(X(B1.reshape(-1, 3))).reshape(-1, 2, 2)
    for (h, t) in b:
        d.line([tuple(h), tuple(t)], fill='#6fb6e8', width=2)
        d.ellipse([h[0] - 2, h[1] - 2, h[0] + 2, h[1] + 2], fill='#9bd36a')
    d.text((6, 4), title, fill='#eeeeee')
    d.text((6, H - 16), 'stretch max %.2f   faces >1.5x: %d  >2x: %d  squashed <0.6x: %d' % (ratio.max(), int((rmax > 1.5).sum()), int((rmax > 2).sum()), int((rmin < 0.6).sum())), fill='#cccccc')
    return im


rows = []
for t in tags:
    tag, label = (t.split(':') + [t])[:2]
    z = np.load(os.path.join(RR, 'results', 'look', tag, mesh + '.npz'))
    box = None
    if zoom:
        x, y, zz, rr_ = [float(v) for v in zoom.split(',')]
        c = np.array([x, y, zz])
        box = np.array([c - rr_, c + rr_, c + [rr_, -rr_, rr_], c + [-rr_, rr_, -rr_]])
    rows.append([panel(z, v, '%s  %s  %s' % (mesh, label, v), box) for v in views])
sheet = Image.new('RGB', (W * len(views), H * len(rows)), '#2b2b2b')
for i, row in enumerate(rows):
    for j, im in enumerate(row):
        sheet.paste(im, (j * W, i * H))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
sheet.save(out); print('saved', out)
