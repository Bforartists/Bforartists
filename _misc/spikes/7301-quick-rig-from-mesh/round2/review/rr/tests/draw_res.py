"""draw_res.py - pictures from results/<tag>/<name>.json (system Python, numpy + Pillow). Mesh grey, bones blue, joints green,
root orange, truth line dim yellow-brown behind. One sheet per mesh: front, side, top.
Usage: python draw_res.py <tag> <name1,name2|all> [--small]  -> pics/<tag>/<name>.png ; and pics/<tag>_sheet.png (contact sheet, front view only)"""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw
W = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
S1 = os.path.normpath(os.path.join(W, '..'))
BG = (0x2b, 0x2b, 0x2b); BLUE = (0x6f, 0xb6, 0xe8); GREEN = (0x9b, 0xd3, 0x6a); ORANGE = (0xe8, 0x96, 0x3c); EDGE = (100, 100, 100); TRUTH = (150, 120, 60)
SS = 2
VIEWS = {'front': (0, 2, np.array([0, -1.0, 0]), 1, -1), 'side': (1, 2, np.array([1.0, 0, 0]), 0, 1), 'top': (0, 1, np.array([0, 0, 1.0]), 2, 1)}
DUMPS = [os.path.join(S1, 'meshes', 'dump'), os.path.join(S1, 'methods', 'review', 'heldout', 'dump')]
TRUTHD = [os.path.join(S1, 'meshes', 'out'), os.path.join(S1, 'methods', 'review', 'heldout', 'out')]


def load_mesh(n):
    for d in DUMPS:
        p = os.path.join(d, n + '.npz')
        if os.path.exists(p):
            z = np.load(p)
            return z['V'], z['F']
    raise KeyError(n)


def load_truth(n):
    for d in TRUTHD:
        p = os.path.join(d, n + '.skel.json')
        if os.path.exists(p):
            return json.load(open(p))


def panel(V, F, bones, truth, view, scale, center, P, label):
    Sz = P * SS
    img = Image.new('RGB', (Sz, Sz), BG)
    dr = ImageDraw.Draw(img)
    h, vv, toview, sax, ssg = VIEWS[view]
    proj = lambda Q: np.stack([(Q[:, h] - center[0]) * scale * SS + Sz / 2, Sz - ((Q[:, vv] - center[1]) * scale * SS + Sz / 2)], 1)
    p2 = proj(V)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    up = np.array([0, 0, 1.0]) if view != 'top' else np.array([0, 1.0, 0])
    li = toview * 0.7 + up * 0.6
    li /= np.linalg.norm(li)
    sh = np.clip(0.18 + 0.82 * np.maximum(n @ li, 0), 0, 1)
    sh[n @ toview < 0] *= 0.35
    g = (30 + 80 * sh).astype(int)
    key = V[F][:, :, sax].mean(1)
    order = np.argsort(key) if ssg > 0 else np.argsort(-key)
    tri = p2[F]
    wire = len(F) <= 12000
    sub = order if len(F) <= 60000 else order[::3]
    for i in sub:
        t = tri[i]
        col = int(g[i])
        dr.polygon([tuple(t[0]), tuple(t[1]), tuple(t[2])], fill=(col, col, col), outline=EDGE if wire else None)
    if truth is not None:
        T = np.array(truth['nodes'])[:, :3]
        q = proj(T)
        for e in truth['edges']:
            dr.line([tuple(q[e[0]]), tuple(q[e[1]])], fill=TRUTH, width=2 * SS)
    for bn in bones:
        hh, tt = proj(np.array([bn['head']]))[0], proj(np.array([bn['tail']]))[0]
        dr.line([tuple(hh), tuple(tt)], fill=BLUE, width=3 * SS)
    for bn in bones:
        for p, col, r in ((bn['head'], ORANGE if bn['parent'] < 0 else GREEN, 3 * SS), (bn['tail'], GREEN, 2.2 * SS)):
            x, y = proj(np.array([p]))[0]
            dr.ellipse([x - r, y - r, x + r, y + r], fill=col)
    img = img.resize((P, P), Image.LANCZOS)
    ImageDraw.Draw(img).text((6, 4), label, fill=(220, 220, 220))
    return img


def sheet(tag, n, P=420, views=('front', 'side', 'top'), truth=True):
    res = json.load(open(os.path.join(W, 'results', tag, n + '.json')))
    V, F = load_mesh(n)
    bones = res['bones']
    allp = np.vstack([V] + [np.array([b['head'], b['tail']]) for b in bones])
    lo, hi = allp.min(0), allp.max(0)
    ext = hi - lo
    imgs = []
    for v in views:
        h, vv = VIEWS[v][0], VIEWS[v][1]
        scale = 0.9 * P / max(ext[h], ext[vv], 1e-9)
        c = ((lo[h] + hi[h]) / 2, (lo[vv] + hi[vv]) / 2)
        imgs.append(panel(V, F, bones, load_truth(n) if truth else None, v, scale, c, P,
                          '%s %s: %d bones, %d chains (truth %d), %s' % (n, v, len(bones), sum(len(c) for c in res['chains']),
                                                                         len((load_truth(n) or {}).get('chains', [])), res['info'].get('method'))))
    out = Image.new('RGB', (P * len(views), P), BG)
    for k, im in enumerate(imgs):
        out.paste(im, (k * P, 0))
    return out


def main():
    tag, names = sys.argv[1], sys.argv[2]
    rd = os.path.join(W, 'results', tag)
    if names == 'all':
        names = [f[:-5] for f in sorted(os.listdir(rd)) if f.endswith('.json') and f != 'scores.json']
    else:
        names = names.split(',')
    od = os.path.join(W, 'pics', tag)
    os.makedirs(od, exist_ok=True)
    for n in names:
        if not os.path.exists(os.path.join(rd, n + '.json')):
            continue
        sheet(tag, n).save(os.path.join(od, n + '.png'))
    print('drawn', len(names))


if __name__ == '__main__':
    main()
