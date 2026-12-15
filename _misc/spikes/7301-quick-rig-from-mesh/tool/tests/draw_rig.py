"""draw_rig.py - pictures of a rig (system Python, numpy + Pillow): mesh grey, bones blue, joints green, root orange.
Usage: python draw_rig.py <rig.json> <out.png> [--pose pose.npz --chain NAME] [--views front,side,top]
Without --pose: rest mesh needs the npz (rest + F) too: pass --mesh pose.npz.  One panel per view; with --pose a second row shows the pose.
The drawing is a painter's algorithm, not a render."""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw
BG = (0x2b, 0x2b, 0x2b); BLUE = (0x6f, 0xb6, 0xe8); GREEN = (0x9b, 0xd3, 0x6a); ORANGE = (0xe8, 0x96, 0x3c); EDGE = (100, 100, 100)
P = 420; SS = 2
VIEWS = {'front': (0, 2, np.array([0, -1.0, 0]), 1, -1), 'side': (1, 2, np.array([1.0, 0, 0]), 0, 1), 'top': (0, 1, np.array([0, 0, 1.0]), 2, 1)}


def draw_panel(V, F, bones, view, scale, center, label=''):
    S = P * SS
    img = Image.new('RGB', (S, S), BG)
    dr = ImageDraw.Draw(img)
    h, vv, toview, sax, ssg = VIEWS[view]
    proj = lambda Q: np.stack([(Q[:, h] - center[0]) * scale * SS + S / 2, S - ((Q[:, vv] - center[1]) * scale * SS + S / 2)], 1)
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
    for bn in bones:
        hh = proj(np.array([bn['head']]))[0]
        tt = proj(np.array([bn['tail']]))[0]
        dr.line([tuple(hh), tuple(tt)], fill=BLUE, width=3 * SS)
    for bn in bones:
        for p, col in ((bn['head'], GREEN),):
            x, y = proj(np.array([p]))[0]
            r = 3 * SS
            dr.ellipse([x - r, y - r, x + r, y + r], fill=ORANGE if bn['parent'] is None else col)
    for bn in bones:
        x, y = proj(np.array([bn['tail']]))[0]
        r = 2 * SS
        dr.ellipse([x - r, y - r, x + r, y + r], fill=GREEN)
    img = img.resize((P, P), Image.LANCZOS)
    ImageDraw.Draw(img).text((6, 4), label, fill=(220, 220, 220))
    return img


def posed_bones(bones, pose_note=None):
    return bones


def main():
    a = sys.argv[1:]
    rigf, outf = a[0], a[1]
    rig = json.load(open(rigf))
    mesh = None
    views = ['front', 'side', 'top']
    chain = None
    meshf = None
    i = 2
    while i < len(a):
        if a[i] == '--mesh':
            meshf = a[i + 1]; i += 2
        elif a[i] == '--views':
            views = a[i + 1].split(','); i += 2
        elif a[i] == '--chain':
            chain = a[i + 1]; i += 2
        else:
            i += 1
    d = np.load(meshf)
    V, F = d['rest'], d['F']
    bones = rig['bones']
    allp = np.vstack([V] + [np.array([b['head'], b['tail']]) for b in bones])
    lo, hi = allp.min(0), allp.max(0)
    ext = hi - lo
    center = {}
    sc = {}
    imgs = []
    for v in views:
        h, vv = VIEWS[v][0], VIEWS[v][1]
        scale = 0.88 * P / max(ext[h], ext[vv], 1e-9)
        c = ((lo[h] + hi[h]) / 2, (lo[vv] + hi[vv]) / 2)
        imgs.append(draw_panel(V, F, bones, v, scale, c, '%s %s rest, %d bones' % (rig['mesh'], v, len(bones))))
    rows = [imgs]
    if chain and (chain.replace('.', '_') in d.files):
        VP = d[chain.replace('.', '_')]
        # posed bones are not exported: show the posed mesh with the rest bones (the mesh moves, bones stay), grey vs blue
        imgs2 = []
        for v in views:
            h, vv = VIEWS[v][0], VIEWS[v][1]
            scale = 0.88 * P / max(ext[h], ext[vv], 1e-9)
            c = ((lo[h] + hi[h]) / 2, (lo[vv] + hi[vv]) / 2)
            imgs2.append(draw_panel(VP, F, bones, v, scale, c, 'rotate first bone of %s by 30 deg' % chain))
        rows.append(imgs2)
    W = P * len(views)
    out = Image.new('RGB', (W, P * len(rows)), BG)
    for r, row in enumerate(rows):
        for k, im in enumerate(row):
            out.paste(im, (k * P, r * P))
    out.save(outf)
    print('saved', outf)


main()
