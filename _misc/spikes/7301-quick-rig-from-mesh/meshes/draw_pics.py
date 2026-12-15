"""draw_pics.py - draws out/pics/<name>.png and out/contact_sheet.png with system Python (numpy + Pillow).

Purpose
    No GPU is allowed headless, so pictures are drawn in software from the vertex/triangle dumps that
    build_meshes.py writes to dump/<name>.npz and the truth graphs out/<name>.skel.json.
Look of a picture (TRACK.md rule 3): background #2b2b2b, mesh grey (shaded fill, edges grey for meshes
    up to 40k triangles), ground-truth centre lines blue #6fb6e8, chain ends green #9bd36a.
    Panels: front view (looking along +Y, X to the right), side view (looking along -X, +Y to the right),
    top view (looking down, X right, Y up). Painter's algorithm (far to near), so it is a picture, not a render.
Usage:  python draw_pics.py [name ...]
"""
import sys
import os
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
DUMP = os.path.join(HERE, 'dump')
PICS = os.path.join(OUT, 'pics')
os.makedirs(PICS, exist_ok=True)
BG = (0x2b, 0x2b, 0x2b)
BLUE = (0x6f, 0xb6, 0xe8)
GREEN = (0x9b, 0xd3, 0x6a)
EDGE = (128, 128, 128)
PANEL = 700
SS = 2


VIEWS = {
    # name: (horizontal axis, vertical axis, unit vector to the viewer, far-first sort axis, sort sign)
    'front': (0, 2, np.array([0, -1.0, 0]), 1, -1),   # viewer at -Y, large y is far -> draw large y first
    'side': (1, 2, np.array([1.0, 0, 0]), 0, 1),      # viewer at +X, small x is far -> draw small x first
    'top': (0, 1, np.array([0, 0, 1.0]), 2, 1),       # viewer at +Z, small z is far -> draw small z first
}


def panel(V, F, skel, view, scale, center, label):
    S = PANEL * SS
    img = Image.new('RGB', (S, S), BG)
    dr = ImageDraw.Draw(img)
    h, vv, toview, sax, ssg = VIEWS[view]
    ch, cv = center

    def proj(P):
        x = (P[:, h] - ch) * scale * SS + S / 2
        y = S - ((P[:, vv] - cv) * scale * SS + S / 2)
        return np.stack([x, y], 1)

    p2 = proj(V)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    nrm = np.cross(b - a, c - a)
    nl = np.linalg.norm(nrm, axis=1, keepdims=True)
    nrm = nrm / np.maximum(nl, 1e-12)
    up = np.array([0, 0, 1.0]) if view != 'top' else np.array([0, 1.0, 0])
    light = toview * 0.7 + up * 0.6 + np.array([-0.35, 0, 0]) * (1 if view != 'side' else 0)
    light = light / np.linalg.norm(light)
    lam = nrm @ light
    shade = np.clip(0.18 + 0.82 * np.maximum(lam, 0), 0, 1)
    shade[nrm @ toview < 0] *= 0.35           # back faces dark (shows flipped normals)
    g = (40 + 120 * shade).astype(int)
    key = V[F][:, :, sax].mean(1)
    order = np.argsort(key) if ssg > 0 else np.argsort(-key)
    wire = len(F) <= 40000
    tri2 = p2[F]
    for i in order:
        t = tri2[i]
        col = int(g[i])
        dr.polygon([tuple(t[0]), tuple(t[1]), tuple(t[2])], fill=(col, col, col), outline=EDGE if wire else None)
    if skel is not None:
        N = np.array(skel['nodes'])
        q = proj(N[:, :3])
        for e in skel['edges']:
            dr.line([tuple(q[e[0]]), tuple(q[e[1]])], fill=BLUE, width=3 * SS // 2 + 1)
        ends = set()
        for chn in skel.get('chains', []):
            ends.add(chn['nodes'][-1])
            if chn['parent'] is None:
                ends.add(chn['nodes'][0])
        for i in ends:
            x, y = q[i]
            r = 4 * SS
            dr.ellipse([x - r, y - r, x + r, y + r], fill=GREEN)
    img = img.resize((PANEL, PANEL), Image.LANCZOS)
    d2 = ImageDraw.Draw(img)
    d2.text((8, 6), label, fill=(220, 220, 220))
    return img


def draw(name):
    d = np.load(os.path.join(DUMP, name + '.npz'))
    V, F = d['V'].astype(float), d['F'].astype(np.int64)
    skel = json.load(open(os.path.join(OUT, name + '.skel.json')))
    lo, hi = V.min(0), V.max(0)
    ext = max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
    scale = PANEL * 0.86 / ext
    mid = (lo + hi) / 2
    labels = {'front': 'front  %s  %d tris' % (name, len(F)),
              'side': 'side   size %.3f x %.3f x %.3f m' % tuple(hi - lo),
              'top': 'top'}
    img = Image.new('RGB', (PANEL * 3, PANEL), BG)
    for k, view in enumerate(('front', 'side', 'top')):
        h, vv = VIEWS[view][0], VIEWS[view][1]
        img.paste(panel(V, F, skel, view, scale, (mid[h], mid[vv]), labels[view]), (PANEL * k, 0))
    img.save(os.path.join(PICS, name + '.png'))
    return img


def main():
    names = sys.argv[1:]
    allnames = json.load(open(os.path.join(OUT, 'manifest.json'))).keys()
    if not names:
        names = list(allnames)
    for n in names:
        draw(n)
        print('drew', n, flush=True)
    # contact sheet from the per-mesh pictures
    cell_w = 1050
    ims = []
    for n in allnames:
        p = os.path.join(PICS, n + '.png')
        if os.path.exists(p):
            im = Image.open(p)
            im = im.resize((cell_w, int(im.height * cell_w / im.width)), Image.LANCZOS)
            ims.append((n, im))
    cols = 2
    rows = (len(ims) + cols - 1) // cols
    ch = ims[0][1].height + 4
    sheet = Image.new('RGB', (cols * cell_w, rows * ch), BG)
    for k, (n, im) in enumerate(ims):
        sheet.paste(im, ((k % cols) * cell_w, (k // cols) * ch))
    sheet.save(os.path.join(OUT, 'contact_sheet.png'))


main()
