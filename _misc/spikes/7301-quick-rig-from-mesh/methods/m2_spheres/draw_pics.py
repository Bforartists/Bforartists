"""draw_pics.py - pictures of the found centre lines (system Python, numpy + Pillow; no GPU).

Purpose
    For each mesh: out\\pics\\<name>.png with front and side view: mesh edges grey, truth blue (thin), found
    lines orange, found end points (degree 1) green.  Mesh vertices/triangles come from the read-only dumps of
    the test-mesh folder (..\\..\\meshes\\dump\\<name>.npz).  Also out\\contact_sheet.png.
Usage: python draw_pics.py [--dir out|out\\tag] [names...]
"""
import sys
import os
import json
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
DUMP = os.path.normpath(os.path.join(HERE, '..', '..', 'meshes', 'dump'))
TRUTH = os.path.normpath(os.path.join(HERE, '..', '..', 'meshes', 'out'))
BG = (0x2b, 0x2b, 0x2b)
GREY = (95, 95, 95)
BLUE = (0x6f, 0xb6, 0xe8)
ORANGE = (0xe8, 0x96, 0x3c)
GREEN = (0x9b, 0xd3, 0x6a)
P = 560


def views():
    return {'front': (0, 2), 'side': (1, 2), 'top': (0, 1)}


def panel(V, F, truth, found, view, title, maxedges=60000):
    h, v = views()[view]
    allp = [V[:, [h, v]]]
    lo = V[:, [h, v]].min(0)
    hi = V[:, [h, v]].max(0)
    sc = (P - 40) / max(hi[0] - lo[0], hi[1] - lo[1], 1e-9)
    ctr = (lo + hi) / 2
    S = 2
    img = Image.new('RGB', (P * S, P * S), BG)
    dr = ImageDraw.Draw(img)

    def pr(X):
        x = (X[:, h] - ctr[0]) * sc * S + P * S / 2
        y = P * S / 2 - (X[:, v] - ctr[1]) * sc * S
        return np.stack([x, y], 1)
    # mesh edges (unique), subsample if huge
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.unique(np.sort(E, 1), axis=0)
    if len(E) > maxedges:
        E = E[np.random.default_rng(0).choice(len(E), maxedges, replace=False)]
    q = pr(V)
    for a, b in E:
        dr.line([tuple(q[a]), tuple(q[b])], fill=GREY, width=1)

    def lines(g, col, w):
        if not g or not g['nodes']:
            return
        X = np.array(g['nodes'])[:, :3]
        q = pr(X)
        for a, b in g['edges']:
            dr.line([tuple(q[a]), tuple(q[b])], fill=col, width=w)
    lines(truth, BLUE, 2)
    lines(found, ORANGE, 4)
    if found and found['nodes']:
        X = np.array(found['nodes'])[:, :3]
        q = pr(X)
        deg = np.zeros(len(X), int)
        for a, b in found['edges']:
            deg[a] += 1
            deg[b] += 1
        for i in np.nonzero(deg == 1)[0]:
            x, y = q[i]
            dr.ellipse([x - 6, y - 6, x + 6, y + 6], fill=GREEN)
    img = img.resize((P, P), Image.LANCZOS)
    ImageDraw.Draw(img).text((8, 6), title, fill=(220, 220, 220))
    return img


def picture(name, d, outpng, suffix=''):
    z = np.load(os.path.join(DUMP, name + '.npz'))
    V, F = z['V'].astype(float), z['F']
    truth = json.load(open(os.path.join(TRUTH, name + '.skel.json')))
    tp = os.path.join(d, name + '.truth.json')
    if os.path.exists(tp):    # transformed variants: mesh dump is untransformed, so skip mesh
        truth = json.load(open(tp))
    found = json.load(open(os.path.join(d, name + '.skel.json')))
    ims = [panel(V, F, truth, found, 'front', name + ' front' + suffix),
           panel(V, F, truth, found, 'side', name + ' side'),
           panel(V, F, truth, found, 'top', name + ' top')]
    W = Image.new('RGB', (P * 3, P), BG)
    for i, im in enumerate(ims):
        W.paste(im, (P * i, 0))
    W.save(outpng)
    return W


def main():
    a = sys.argv[1:]
    d = os.path.join(HERE, 'out')
    if '--dir' in a:
        d = os.path.join(HERE, a[a.index('--dir') + 1])
        a = [x for x in a if x not in ('--dir', a[a.index('--dir') + 1])]
    names = a or list(json.load(open(os.path.join(TRUTH, 'manifest.json'))).keys())
    pics = os.path.join(d, 'pics')
    os.makedirs(pics, exist_ok=True)
    ims = []
    for n in names:
        if not os.path.exists(os.path.join(d, n + '.skel.json')):
            continue
        ims.append(picture(n, d, os.path.join(pics, n + '.png')))
        print('drew', n, flush=True)
    if len(names) > 3 and ims:
        cols = 1
        w, h = ims[0].size
        w2, h2 = w // 2, h // 2
        rows = (len(ims) + cols - 1) // cols
        sheet = Image.new('RGB', (w2 * cols, h2 * rows), BG)
        for i, im in enumerate(ims):
            sheet.paste(im.resize((w2, h2), Image.LANCZOS), ((i % cols) * w2, (i // cols) * h2))
        sheet.save(os.path.join(d, 'contact_sheet.png'))


if __name__ == '__main__':
    main()
