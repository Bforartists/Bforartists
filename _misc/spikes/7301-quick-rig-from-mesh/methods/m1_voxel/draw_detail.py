"""draw_detail.py - Detail comparison picture: rows = meshes, columns = Detail 0, 0.25, 0.5, 0.75, 1.0 (front view).
Reads sweep/<name>_d<detail>.skel.json (made by run_all.py --tag _d<detail> --params '{"detail": d}'); writes sweep/detail_compare.png.
Colours as in draw_pics.py (mesh grey, truth blue, found orange, end points green, branch points white)."""
import os, json
import numpy as np
from PIL import Image, ImageDraw
M = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes'
HERE = os.path.dirname(os.path.abspath(__file__))
rows = ['duck_rubber', 'tree_bare', 'glove_hand']
dets = ['0.0', '0.25', '0.5', '0.75', '1.0']
P = 520; SS = 2
BG = (0x2b, 0x2b, 0x2b); GREY = (85, 85, 85); BLUE = (0x6f, 0xb6, 0xe8); ORANGE = (0xe8, 0x96, 0x3c); GREEN = (0x9b, 0xd3, 0x6a)


def cell(V, F, truth, found, scale, mid, label, rng):
    S = P * SS
    img = Image.new('RGB', (S, S), BG); dr = ImageDraw.Draw(img)
    pr = lambda X: np.stack([(X[:, 0] - mid[0]) * scale * SS + S / 2, S - ((X[:, 2] - mid[1]) * scale * SS + S / 2)], 1)
    p2 = pr(V)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    if len(E) > 60000:
        E = E[rng.choice(len(E), 60000, replace=False)]
    for a, b in E:
        dr.line([tuple(p2[a]), tuple(p2[b])], fill=GREY, width=1)
    tn = np.array(truth['nodes']); q = pr(tn[:, :3])
    for a, b in truth['edges']:
        dr.line([tuple(q[a]), tuple(q[b])], fill=BLUE, width=2)
    fn = np.array(found['nodes']); q = pr(fn[:, :3]); deg = np.zeros(len(fn), int)
    for a, b in found['edges']:
        dr.line([tuple(q[a]), tuple(q[b])], fill=ORANGE, width=4); deg[a] += 1; deg[b] += 1
    for i in range(len(fn)):
        x, y = q[i]
        if deg[i] == 1:
            r = 5 * SS; dr.ellipse([x - r, y - r, x + r, y + r], fill=GREEN)
        elif deg[i] >= 3:
            r = 3 * SS; dr.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255))
    img = img.resize((P, P), Image.LANCZOS)
    ImageDraw.Draw(img).text((8, 6), label, fill=(230, 230, 230))
    return img


sheet = Image.new('RGB', (P * len(dets), P * len(rows)), BG)
for r, n in enumerate(rows):
    d = np.load(M + '/dump/%s.npz' % n); V, F = d['V'].astype(float), d['F'].astype(np.int64)
    truth = json.load(open(M + '/out/%s.skel.json' % n))
    lo, hi = V.min(0), V.max(0); mid = ((lo + hi) / 2)[[0, 2]]
    scale = P * 0.9 / max(hi[0] - lo[0], hi[2] - lo[2])
    for c, dv in enumerate(dets):
        found = json.load(open(os.path.join(HERE, 'sweep', '%s_d%s.skel.json' % (n, dv))))
        deg = np.zeros(len(found['nodes']), int)
        for a, b in found['edges']:
            deg[a] += 1; deg[b] += 1
        lab = '%s  Detail %s  ends %d  branches %d' % (n, dv, (deg == 1).sum(), (deg >= 3).sum())
        sheet.paste(cell(V, F, truth, found, scale, mid, lab, np.random.default_rng(0)), (c * P, r * P))
sheet.save(os.path.join(HERE, 'sweep', 'detail_compare.png'))
print('ok')
