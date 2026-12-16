"""draw.py - pictures for m3_contract with system Python (numpy + Pillow); no GPU needed.
Usage: python draw.py [--tag t] [name ...]  -> out/pics/<name><tag>.png (front + side) and out/contact_sheet.png
Reads the mesh dump ..\\..\\meshes\\dump\\<name>.npz (read only), the truth skel json and out/<name><tag>.skel.json.
Mesh edges grey (every edge for up to 40k triangles, else a thinned subset), truth blue thin, found orange,
found end points (degree 1) green, found branch points (degree >= 3) white."""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
M = os.path.join(HERE, '..', '..', 'meshes')
BG = (0x2b, 0x2b, 0x2b); GREY = (110, 110, 110); BLUE = (0x6f, 0xb6, 0xe8); ORANGE = (0xe8, 0x96, 0x3c); GREEN = (0x9b, 0xd3, 0x6a)
P = 760
ALL = ["duck_rubber", "tree_bare", "tree_bare_shells", "tree_bare_dense", "tentacle", "snake_coiled", "tail_fluffy",
       "hose_loop", "octopus", "starfish", "glove_hand", "cactus", "teddy_biped", "balloon_dog", "flower_stalk",
       "lamp_desk", "scarf_ribbon", "duck_rubber_lowpoly", "tentacle_open", "robot_arm_blocks"]

def panel(V, E, truth, found, h, v, scale, mid, label):
    S = P * 2
    img = Image.new('RGB', (S, S), BG); dr = ImageDraw.Draw(img)
    def pr(X): return np.stack([(X[:, h] - mid[0]) * scale * 2 + S / 2, S - ((X[:, v] - mid[1]) * scale * 2 + S / 2)], 1)
    q = pr(V)
    for a, b in E: dr.line([tuple(q[a]), tuple(q[b])], fill=GREY, width=1)
    if truth is not None:
        T = np.array(truth['nodes'])[:, :3]; tq = pr(T)
        for a, b in truth['edges']: dr.line([tuple(tq[a]), tuple(tq[b])], fill=BLUE, width=2)
    if found is not None and found['nodes']:
        N = np.array(found['nodes'])[:, :3]; fq = pr(N)
        deg = np.zeros(len(N), int)
        for a, b in found['edges']:
            dr.line([tuple(fq[a]), tuple(fq[b])], fill=ORANGE, width=4); deg[a] += 1; deg[b] += 1
        for i in range(len(N)):
            if deg[i] == 1: r = 7; dr.ellipse([fq[i][0] - r, fq[i][1] - r, fq[i][0] + r, fq[i][1] + r], fill=GREEN)
            elif deg[i] >= 3: r = 6; dr.ellipse([fq[i][0] - r, fq[i][1] - r, fq[i][0] + r, fq[i][1] + r], outline=(255, 255, 255), width=2)
    img = img.resize((P, P), Image.LANCZOS); ImageDraw.Draw(img).text((8, 6), label, fill=(220, 220, 220))
    return img

def draw(name, tag=''):
    d = np.load(os.path.join(M, 'dump', name + '.npz')); V = d['V'].astype(float); F = d['F'].astype(np.int64)
    E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
    if len(F) > 40000:
        E = E[np.random.RandomState(0).rand(len(E)) < 40000 * 1.5 / len(E)]
    truth = json.load(open(os.path.join(M, 'out', name + '.skel.json')))
    fp = os.path.join(HERE, 'out', name + tag + '.skel.json')
    found = json.load(open(fp)) if os.path.exists(fp) else None
    lo, hi = V.min(0), V.max(0); ext = max(hi - lo); sc = P * 0.88 / ext; mid = (lo + hi) / 2
    nn = len(found['nodes']) if found else 0
    img = Image.new('RGB', (P * 2, P), BG)
    img.paste(panel(V, E, truth, found, 0, 2, sc, (mid[0], mid[2]), 'front  %s%s  found nodes %d' % (name, tag, nn)), (0, 0))
    img.paste(panel(V, E, truth, found, 1, 2, sc, (mid[1], mid[2]), 'side  grey mesh, blue truth, orange found, green ends'), (P, 0))
    os.makedirs(os.path.join(HERE, 'out', 'pics'), exist_ok=True)
    img.save(os.path.join(HERE, 'out', 'pics', name + tag + '.png')); return img

if __name__ == '__main__':
    a = sys.argv[1:]; tag = ''
    if '--tag' in a:
        tag = '.' + a[a.index('--tag') + 1]; del a[a.index('--tag'):a.index('--tag') + 2]
    names = a or ALL
    ims = [(n, draw(n, tag)) for n in names]
    if not a:
        w = 1000; sm = [im.resize((w, int(im.height * w / im.width)), Image.LANCZOS) for _, im in ims]
        rows = (len(sm) + 1) // 2; h = sm[0].height
        sheet = Image.new('RGB', (2 * w, rows * h), BG)
        for k, im in enumerate(sm): sheet.paste(im, ((k % 2) * w, (k // 2) * h))
        sheet.save(os.path.join(HERE, 'out', 'contact_sheet%s.png' % tag))
