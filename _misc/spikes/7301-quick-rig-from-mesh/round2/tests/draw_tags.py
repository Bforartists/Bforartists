"""draw_tags.py OUT.png VIEW TAG1,TAG2,TAG3 mesh1 mesh2 ...: one row per mesh, one column per results tag (front|side|top view)."""
import os, sys, json
import numpy as np
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, 'draw_rigs.py')).read().replace('\nmain()\n', '\n')
ns = {'__file__': os.path.join(here, 'draw_rigs.py')}
exec(compile(src, 'draw_rigs', 'exec'), ns)
REV, panel, VIEWS, W, H = ns['REV'], ns['panel'], ns['VIEWS'], ns['W'], ns['H']
out, view, tags, names = sys.argv[1], sys.argv[2], sys.argv[3].split(','), sys.argv[4:]
v = [x for x in VIEWS if x[0] == view][0]
sheet = Image.new('RGB', (W * len(tags), H * len(names)), '#2b2b2b')
for r, m in enumerate(names):
    z = np.load(os.path.join(REV, 'dump', m + '.npz'))
    mesh = {'V': z['V'].astype(float), 'E': z['E']}
    for c, t in enumerate(tags):
        f = os.path.join(REV, 'results', t, m + '.json')
        res = json.load(open(f)) if os.path.exists(f) else None
        sheet.paste(panel(mesh, res, v, '%s %s: %s bones, %s chains' % (t, m, res and res['nbones'], res and res['nchains'])), (c * W, r * H))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
sheet.save(out)
print('saved', out)
