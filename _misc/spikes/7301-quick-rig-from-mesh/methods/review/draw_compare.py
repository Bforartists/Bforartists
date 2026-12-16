"""draw_compare.py - comparison contact sheets: compare/<mesh>.png (system Python, numpy + Pillow).

Columns: truth, m1 voxel, m2 spheres, m3 contraction, then any extra result folders given (combination).
Rows: front (look along +Y), side (look along -X), top (look down).  Mesh shaded grey (painter's algorithm, a
drawing not a render), truth blue (thin and dim in the method columns), found lines orange, found end points
green, found branch points white.  The label under each panel gives ends/branches found (truth).
Usage: python draw_compare.py <set: orig|heldout> <col1_label=dir> ... [--names a,b]
"""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
BG = (0x2b, 0x2b, 0x2b); BLUE = (0x6f, 0xb6, 0xe8); DIMBLUE = (70, 110, 140); GREEN = (0x9b, 0xd3, 0x6a)
ORANGE = (0xe8, 0x96, 0x3c); WHITE = (235, 235, 235); EDGE = (110, 110, 110)
P = 380; SS = 2
VIEWS = {'front': (0, 2, np.array([0, -1.0, 0]), 1, -1), 'side': (1, 2, np.array([1.0, 0, 0]), 0, 1),
         'top': (0, 1, np.array([0, 0, 1.0]), 2, 1)}
SETS = {'orig': ('../../meshes/out', '../../meshes/dump'), 'heldout': ('heldout/out', 'heldout/dump')}


def mesh_layer(V, F, view, scale, center):
    S = P * SS
    img = Image.new('RGB', (S, S), BG)
    dr = ImageDraw.Draw(img)
    h, vv, toview, sax, ssg = VIEWS[view]
    proj = lambda Q: np.stack([(Q[:, h] - center[0]) * scale * SS + S / 2, S - ((Q[:, vv] - center[1]) * scale * SS + S / 2)], 1)
    p2 = proj(V)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    n = np.cross(b - a, c - a); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    up = np.array([0, 0, 1.0]) if view != 'top' else np.array([0, 1.0, 0])
    li = toview * 0.7 + up * 0.6; li /= np.linalg.norm(li)
    sh = np.clip(0.18 + 0.82 * np.maximum(n @ li, 0), 0, 1)
    sh[n @ toview < 0] *= 0.35
    g = (35 + 95 * sh).astype(int)
    key = V[F][:, :, sax].mean(1)
    order = np.argsort(key) if ssg > 0 else np.argsort(-key)
    tri = p2[F]
    wire = len(F) <= 20000
    for i in order:
        t = tri[i]; col = int(g[i])
        dr.polygon([tuple(t[0]), tuple(t[1]), tuple(t[2])], fill=(col, col, col), outline=EDGE if wire else None)
    return img, proj


def overlay(base, proj, truth, found, view):
    img = base.copy()
    dr = ImageDraw.Draw(img)
    T = np.array(truth['nodes'])[:, :3]
    qt = proj(T)
    w_t = 2 if found is not None else 4
    for e in truth['edges']:
        dr.line([tuple(qt[e[0]]), tuple(qt[e[1]])], fill=DIMBLUE if found is not None else BLUE, width=w_t)
    G = truth if found is None else found
    if found is None:
        ends = set()
        for chn in truth.get('chains', []):
            ends.add(chn['nodes'][-1])
            if chn['parent'] is None:
                ends.add(chn['nodes'][0])
        for i in ends:
            x, y = qt[i]; r = 4 * SS
            dr.ellipse([x - r, y - r, x + r, y + r], fill=GREEN)
        return img
    N = np.array(found['nodes'])
    if len(N) == 0:
        return img
    q = proj(N[:, :3])
    deg = np.zeros(len(N), int)
    for a, b in found['edges']:
        dr.line([tuple(q[a]), tuple(q[b])], fill=ORANGE, width=3 * SS)
        deg[a] += 1; deg[b] += 1
    for i in np.where(deg == 1)[0]:
        x, y = q[i]; r = 3.5 * SS
        dr.ellipse([x - r, y - r, x + r, y + r], fill=GREEN)
    for i in np.where(deg >= 3)[0]:
        x, y = q[i]; r = 2.5 * SS
        dr.ellipse([x - r, y - r, x + r, y + r], fill=WHITE)
    for i in np.where(deg == 0)[0]:
        x, y = q[i]; r = 2 * SS
        dr.ellipse([x - r, y - r, x + r, y + r], outline=ORANGE)
    return img


def topo(g):
    deg = np.zeros(len(g['nodes']), int)
    seen = set()
    for a, b in g['edges']:
        k = (min(a, b), max(a, b))
        if a == b or k in seen:
            continue
        seen.add(k); deg[a] += 1; deg[b] += 1
    return int((deg == 1).sum()), int((deg >= 3).sum())


def draw(setname, name, cols, outdir):
    tdir, ddir = [os.path.normpath(os.path.join(HERE, s)) for s in SETS[setname]]
    d = np.load(os.path.join(ddir, name + '.npz'))
    V, F = d['V'].astype(float), d['F'].astype(np.int64)
    truth = json.load(open(os.path.join(tdir, name + '.skel.json')))
    lo, hi = V.min(0), V.max(0)
    scale = P * 0.88 / max(hi - lo)
    mid = (lo + hi) / 2
    te, tb = topo(truth)
    ncol = 1 + len(cols)
    sheet = Image.new('RGB', (P * ncol, P * 3 + 22), BG)
    ds = ImageDraw.Draw(sheet)
    for r, view in enumerate(('front', 'side', 'top')):
        h, vv = VIEWS[view][0], VIEWS[view][1]
        base, proj = mesh_layer(V, F, view, scale, (mid[h], mid[vv]))
        panels = [('truth  ends %d  branch %d' % (te, tb), overlay(base, proj, truth, None, view))]
        for lab, cdir in cols:
            p = os.path.join(cdir, name + '.skel.json')
            if not os.path.exists(p):
                panels.append((lab + ' (no result)', base.copy()))
                continue
            g = json.load(open(p))
            e, b = topo(g)
            panels.append(('%s  ends %d  branch %d' % (lab, e, b), overlay(base, proj, truth, g, view)))
        for c, (lab, im) in enumerate(panels):
            im = im.resize((P, P), Image.LANCZOS)
            dd = ImageDraw.Draw(im)
            dd.text((6, 4), (lab if r == 0 else view), fill=(225, 225, 225))
            sheet.paste(im, (c * P, 22 + r * P))
    ds.text((6, 4), '%s   %d triangles   size %.3f x %.3f x %.3f m   blue truth, orange found, green ends, white branch points' % (
        name, len(F), *(hi - lo)), fill=(230, 230, 230))
    os.makedirs(outdir, exist_ok=True)
    sheet.save(os.path.join(outdir, name + '.png'))


def main():
    a = sys.argv[1:]
    names = None
    if '--names' in a:
        names = a[a.index('--names') + 1].split(','); i = a.index('--names'); a = a[:i] + a[i + 2:]
    out = os.path.join(HERE, 'compare')
    if '--out' in a:
        out = a[a.index('--out') + 1]; i = a.index('--out'); a = a[:i] + a[i + 2:]
    setname = a[0]
    cols = [tuple(x.split('=', 1)) for x in a[1:]]
    tdir = os.path.normpath(os.path.join(HERE, SETS[setname][0]))
    names = names or list(json.load(open(os.path.join(tdir, 'manifest.json'))).keys())
    for n in names:
        draw(setname, n, cols, out)
        print('drew', n, flush=True)


main()
