"""draw_pics.py - pictures of found centre lines (system Python, numpy + Pillow; no GPU).
Panels: front (X right, Z up) and side (Y right, Z up). Mesh edges grey, truth blue thin, found orange,
found end points green, found branch points white.  Mesh geometry comes from ../../meshes/dump/<name>.npz (read only).
Usage: python draw_pics.py OUTDIR [TAG] [name,name]  -> OUTDIR/pics/<name><TAG>.png and OUTDIR/contact_sheet<TAG>.png"""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw
M = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes'
out = sys.argv[1]; tag = sys.argv[2] if len(sys.argv) > 2 else ''
names = sys.argv[3].split(',') if len(sys.argv) > 3 else list(json.load(open(M + '/out/manifest.json')).keys())
os.makedirs(out + '/pics', exist_ok=True)
BG = (0x2b, 0x2b, 0x2b); GREY = (95, 95, 95); BLUE = (0x6f, 0xb6, 0xe8); ORANGE = (0xe8, 0x96, 0x3c); GREEN = (0x9b, 0xd3, 0x6a)
P = 700; SS = 2


def panel(V, F, truth, found, hax, vax, scale, mid, label, rng):
    S = P * SS
    img = Image.new('RGB', (S, S), BG)
    dr = ImageDraw.Draw(img)
    pr = lambda X: np.stack([(X[:, hax] - mid[0]) * scale * SS + S / 2, S - ((X[:, vax] - mid[1]) * scale * SS + S / 2)], 1)
    p2 = pr(V)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    if len(E) > 120000:
        E = E[rng.choice(len(E), 120000, replace=False)]
    for a, b in E:
        dr.line([tuple(p2[a]), tuple(p2[b])], fill=GREY, width=1)
    tn = np.array(truth['nodes'])
    q = pr(tn[:, :3])
    for a, b in truth['edges']:
        dr.line([tuple(q[a]), tuple(q[b])], fill=BLUE, width=2)
    if found['nodes']:
        fn = np.array(found['nodes'])
        q = pr(fn[:, :3])
        deg = np.zeros(len(fn), int)
        for a, b in found['edges']:
            dr.line([tuple(q[a]), tuple(q[b])], fill=ORANGE, width=3 * SS // 2 + 1)
            deg[a] += 1; deg[b] += 1
        for i in range(len(fn)):
            if deg[i] == 1:
                r = 4 * SS; x, y = q[i]
                dr.ellipse([x - r, y - r, x + r, y + r], fill=GREEN)
            elif deg[i] >= 3:
                r = 3 * SS; x, y = q[i]
                dr.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255))
    img = img.resize((P, P), Image.LANCZOS)
    ImageDraw.Draw(img).text((8, 6), label, fill=(220, 220, 220))
    return img


ims = []
for n in names:
    f = os.path.join(out, '%s%s.skel.json' % (n, tag))
    if not os.path.exists(f):
        continue
    d = np.load(M + '/dump/%s.npz' % n)
    V, F = d['V'].astype(float), d['F'].astype(np.int64)
    truth = json.load(open(M + '/out/%s.skel.json' % n)); found = json.load(open(f))
    lo, hi = V.min(0), V.max(0); mid = (lo + hi) / 2
    scale = P * 0.86 / max(hi - lo)
    rng = np.random.default_rng(0)
    nd = len(found['nodes']); ne = len(found['edges'])
    im = Image.new('RGB', (3 * P, P), BG)
    im.paste(panel(V, F, truth, found, 0, 2, scale, (mid[0], mid[2]), 'front %s%s  nodes %d' % (n, tag, nd), rng), (0, 0))
    im.paste(panel(V, F, truth, found, 1, 2, scale, (mid[1], mid[2]), 'side  size %.3f %.3f %.3f' % tuple(hi - lo), rng), (P, 0))
    im.paste(panel(V, F, truth, found, 0, 1, scale, (mid[0], mid[1]), 'top', rng), (2 * P, 0))
    im.save(os.path.join(out, 'pics', '%s%s.png' % (n, tag)))
    ims.append(im)
    print('drew', n, flush=True)
cw = 1000
cells = [i.resize((cw, int(i.height * cw / i.width))) for i in ims]
if cells:
    cols = 2; rows = (len(cells) + 1) // 2; ch = cells[0].height
    sheet = Image.new('RGB', (cols * cw, rows * ch), BG)
    for k, c in enumerate(cells):
        sheet.paste(c, ((k % cols) * cw, (k // cols) * ch))
    sheet.save(os.path.join(out, 'contact_sheet%s.png' % tag))
