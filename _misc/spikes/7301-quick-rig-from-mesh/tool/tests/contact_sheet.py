"""contact_sheet.py - R2 contact sheets from results/<tag>/*.json: one tile per mesh (front and side view, mesh grey, bones blue, joints green, root orange,
truth line dim brown), title = mesh, method, bones, chains (truth). Usage: python contact_sheet.py <tag> -> pics/<tag>_sheet_orig.png, pics/<tag>_sheet_heldout.png"""
import sys, os, json
import numpy as np
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import draw_res as D
W = D.W
tag = sys.argv[1]
S1 = D.S1
man_o = list(json.load(open(os.path.join(S1, 'meshes', 'out', 'manifest.json'))))
man_h = list(json.load(open(os.path.join(S1, 'methods', 'review', 'heldout', 'out', 'manifest.json'))))
P = 300
for name, lst in (('orig', man_o), ('heldout', man_h)):
    tiles = []
    for n in lst:
        if not os.path.exists(os.path.join(W, 'results', tag, n + '.json')):
            continue
        im = D.sheet(tag, n, P=P, views=('front', 'side'))
        tiles.append(im)
    cols = 2 if name == 'orig' else 2
    rows = (len(tiles) + cols - 1) // cols
    w, h = tiles[0].size
    out = Image.new('RGB', (w * cols, h * rows), D.BG)
    for k, t in enumerate(tiles):
        out.paste(t, ((k % cols) * w, (k // cols) * h))
    f = os.path.join(W, 'pics', '%s_sheet_%s.png' % (tag, name))
    out.save(f)
    print('saved', f, out.size, len(tiles))
